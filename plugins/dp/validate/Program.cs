// dp-validate: runs a Data Platform package folder through the Host's OWN registration stages, locally.
// The stage classes come from the Data Platform image this program is built against, so the checks are always the Host's.
// What differs from a real registration (and why):
//   Checkout   -> the folder is read as it is (no git).
//   Classes    -> local docker build (and Dockerfile.test) instead of ProcMon; the class manifest checks are a subset of ProcMon's.
//   Conformance-> the Host's suite, with the class run by `docker run -i` instead of a ProcMon execution; no previous spec (no compatibility check).
//   Migrations, Tools, PackageTests -> the Host's code against a throwaway Postgres.
//   ContractTest -> datacontract-cli in a container (the same tool the platform's contract-test class runs).
//   Version binding, upgrade rules, Publish/Switch -> need a registered Host: use the dev stack (dp-register).
using System.Diagnostics;
using System.Reflection;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using DataPlatform.Contracts.Manifests;
using DataPlatform.Contracts.Reading;
using DataPlatform.Contracts.Registration;
using DataPlatform.Contracts.Schemas;
using DataPlatform.Datasets;
using DataPlatform.Datasets.Migrations;
using DataPlatform.Datasets.PackageTests;
using DataPlatform.Datasets.Tools;
using DataPlatform.Registry;
using DataPlatform.Registry.Classes;
using DataPlatform.Registry.ContractTests;
using DataPlatform.Registry.Git;
using DataPlatform.Registry.Persistence;
using DataPlatform.Registry.Pipeline;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

var pkg = args.Length > 0 ? args[0] : "/pkg";
var quick = args.Contains("--quick");
string Env(string name, string fallback = "") => Environment.GetEnvironmentVariable(name) is { Length: > 0 } v ? v : fallback;
var org = Env("DP_ALLOWED_ORG", "your-org");
var repoName = Env("DP_REPO_NAME", "dp-package");
var pepper = Env("DP_PEPPER", Convert.ToBase64String(Guid.NewGuid().ToByteArray()) + Convert.ToBase64String(Guid.NewGuid().ToByteArray()));
var datasets = new DatasetOptions(Env("DP_ADMIN_CONN"), pepper, Env("DP_PG_HOST", "postgres"), 5432);

var registry = typeof(RegistrationContext).Assembly;
var runtime = AppDomain.CurrentDomain.GetAssemblies().FirstOrDefault(a => a.GetName().Name == "DataPlatform.Runtime")
              ?? Assembly.Load("DataPlatform.Runtime");
var catalog = SchemaCatalog.FromEmbedded();
var registryOptions = Options.Create(new RegistryOptions { AllowedOrgs = Env("DP_ALLOWED_ORGS", org).Split(',', StringSplitOptions.RemoveEmptyEntries) });

var services = new ServiceCollection();
services.AddSingleton(datasets);
services.AddDataPlatformDatasets();
var sp = services.BuildServiceProvider();

var registrar = new DockerClassRegistrar(pkg, Env("DP_GIT_TOKEN"));
var runner = new DockerClassRunner(registrar);

object Make(Assembly asm, string type, params object?[] ctorArgs) =>
    Activator.CreateInstance(asm.GetType(type, throwOnError: true)!, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, ctorArgs, null)!;
object Log(Assembly asm, string type) => Activator.CreateInstance(typeof(NullLogger<>).MakeGenericType(asm.GetType(type, true)!))!;
T Stub<T>() where T : class => DefaultProxy.Create<T>();

var stages = new List<(string Name, Func<object> Create, bool NeedsDocker)>
{
    ("manifest", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.ManifestStage", catalog, Stub<IPackageRepository>(), registryOptions), false),
    ("staticChecks", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.StaticChecksStage", catalog, new AdditiveMigrationChecker(), Options.Create(new UiOptions())), false),
    ("classes", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.ClassesStage",
        Make(registry, "DataPlatform.Registry.Classes.ClassPinResolver", new LsRemoteGitClient(Env("DP_GIT_TOKEN")), registryOptions), registrar,
        Log(registry, "DataPlatform.Registry.Pipeline.Stages.ClassesStage")), true),
    ("conformance", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.ConformanceStage",
        Make(registry, "DataPlatform.Registry.Conformance.ConformanceSuite", runner, catalog), new NoPreviousSpec(),
        Log(registry, "DataPlatform.Registry.Pipeline.Stages.ConformanceStage")), true),
    ("migrations", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.MigrationsStage", sp.GetRequiredService<IDatasetProvisioner>(), Stub<IPackageRepository>()), true),
    ("contractTest", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.ContractTestStage", new DockerContractTestRunner(datasets, Env("DP_NETWORK"), Env("DP_CONTRACT_IMAGE")), datasets), true),
    ("tools", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.ToolsStage", sp.GetRequiredService<IToolPreparer>(), new NoPreviousTools()), true),
    ("packageTests", () => Make(registry, "DataPlatform.Registry.Pipeline.Stages.PackageTestsStage", sp.GetRequiredService<IPackageSqlTestRunner>(), sp.GetRequiredService<IDatasetProvisioner>()), true),
    ("compile", () => Make(runtime, "DataPlatform.Runtime.Registration.CompileStage"), false),
};

var request = new RegistrationRequest(Guid.NewGuid(), $"https://github.com/{org}/{repoName}", "local", new Requester("dp-validate", IsAdmin: true));
var context = new RegistrationContext(request, Path.Combine(Path.GetTempPath(), "dp-validate")) { Phase = RegistrationPhase.Plan };
context.Files = new DirectoryPackageFiles(pkg);
context.ResolvedSha = new string('0', 40);

Console.WriteLine($"dp-validate {pkg}  (Host {typeof(RegistrationContext).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion})");
var failed = false;
foreach (var (name, create, needsDocker) in stages)
{
    if (quick && needsDocker)
    {
        if (name == "classes") context.RegisteredClasses = [];
        Console.WriteLine($"  SKIP   {name} (--quick)");
        continue;
    }

    var watch = Stopwatch.StartNew();
    var stage = (IRegistrationStage)create();
    StageResult result;
    try
    {
        result = await stage.RunAsync(context, CancellationToken.None);
    }
    catch (Exception ex)
    {
        Console.WriteLine($"  FAIL   {name}: unexpected error {ex.GetType().Name}: {ex.Message}");
        failed = true;
        break;
    }

    if (result.Outcome == StageOutcomeKind.Failed)
    {
        Console.WriteLine($"  FAIL   {name} ({watch.ElapsedMilliseconds} ms)");
        foreach (var issue in result.Issues) Console.WriteLine($"         {issue.Code}: {issue.Message}{(issue.Path is null ? "" : $"  [{issue.Path}]")}");
        if (result.Issues.Count == 0) Console.WriteLine($"         {result.Message}");
        failed = true;
        break;
    }

    Console.WriteLine($"  {(result.Outcome == StageOutcomeKind.Skipped ? "SKIP" : "PASS")}   {name}: {result.Message} ({watch.ElapsedMilliseconds} ms)");
}

Console.WriteLine(failed ? "RESULT: FAILED — fix the first failed stage and run again." : quick ? "RESULT: quick checks passed (run without --quick for the full check)." : "RESULT: PASSED — the package passes every stage a registration runs before Publish.");
return failed ? 1 : 0;

/// <summary>A stub for a Host seam this tool does not need: every call returns the default (null, false, empty).</summary>
public class DefaultProxy : DispatchProxy
{
    public static T Create<T>() where T : class => DispatchProxy.Create<T, DefaultProxy>();

    protected override object? Invoke(MethodInfo? method, object?[]? args)
    {
        var type = method!.ReturnType;
        if (type == typeof(Task)) return Task.CompletedTask;
        if (type.IsGenericType && type.GetGenericTypeDefinition() == typeof(Task<>))
        {
            var inner = type.GetGenericArguments()[0];
            var value = inner.IsValueType ? Activator.CreateInstance(inner) : null;
            return typeof(Task).GetMethod(nameof(Task.FromResult))!.MakeGenericMethod(inner).Invoke(null, [value]);
        }
        return type.IsValueType && type != typeof(void) ? Activator.CreateInstance(type) : null;
    }
}

public class NoPreviousSpec : IPreviousSpecProvider
{
    public Task<string?> GetAsync(string classKey, CancellationToken ct) => Task.FromResult<string?>(null);
}

public class NoPreviousTools : IPreviousToolsProvider
{
    public Task<IReadOnlyDictionary<string, PreviousTool>> GetAsync(string packageName, CancellationToken ct) =>
        Task.FromResult<IReadOnlyDictionary<string, PreviousTool>>(new Dictionary<string, PreviousTool>());
}

/// <summary>Resolves an external class ref with git ls-remote (tag, peeled tag, branch; a 40-hex SHA as it is).</summary>
public class LsRemoteGitClient(string token) : IGitClient
{
    public Task<CheckoutResult> CloneAtRefAsync(GitRepoUrl repo, string gitRef, string targetDir, CancellationToken ct) => throw new NotSupportedException();

    public async Task<string> ResolveRefAsync(GitRepoUrl repo, string gitRef, CancellationToken ct)
    {
        if (gitRef.Length == 40 && gitRef.All(Uri.IsHexDigit)) return gitRef.ToLowerInvariant();
        var (code, output) = await Shell.RunAsync("git", ["ls-remote", Shell.RepoUrl(repo.Org, repo.Repo, token), gitRef, $"{gitRef}^{{}}"], null, ct);
        if (code != 0) throw new GitRefNotFoundException(gitRef);
        var lines = output.Split('\n', StringSplitOptions.RemoveEmptyEntries).Select(l => l.Split('\t')).Where(p => p.Length == 2).ToList();
        var pick = lines.FirstOrDefault(p => p[1].EndsWith("^{}", StringComparison.Ordinal)) ?? lines.FirstOrDefault();
        return pick?[0] ?? throw new GitRefNotFoundException(gitRef);
    }
}

/// <summary>Builds a class like ProcMon does: manifest.json + Dockerfile in the context dir, Dockerfile.test run first when present.</summary>
public class DockerClassRegistrar(string packageDir, string token) : IClassRegistrar
{
    public Dictionary<string, string> Images { get; } = new(StringComparer.Ordinal);

    public async Task<RegisteredClassResult> RegisterAsync(PinnedClass pin, CancellationToken ct)
    {
        string dir;
        if (pin.Sha.All(c => c == '0'))
        {
            dir = Path.Combine(packageDir, pin.ContextDir ?? ".");
        }
        else
        {
            var clone = Path.Combine(Path.GetTempPath(), "dp-validate-classes", pin.ClassName);
            if (!Directory.Exists(clone))
            {
                var uri = new Uri(pin.GitUrl);
                var parts = uri.AbsolutePath.Trim('/').Split('/');
                var url = Shell.RepoUrl(parts[0], parts[1].EndsWith(".git", StringComparison.Ordinal) ? parts[1][..^4] : parts[1], token);
                await Must(Shell.RunAsync("git", ["clone", "--quiet", url, clone], null, ct), ClassRegistrationErrorCode.GitOperationFailed, $"git clone of {pin.GitUrl} failed");
                await Must(Shell.RunAsync("git", ["-C", clone, "checkout", "--quiet", "--detach", pin.Sha], null, ct), ClassRegistrationErrorCode.GitOperationFailed, $"git checkout {pin.Sha} failed");
            }
            dir = Path.Combine(clone, pin.ContextDir ?? ".");
        }

        var manifestPath = Path.Combine(dir, "manifest.json");
        if (!File.Exists(manifestPath)) throw new ClassRegistrationException(ClassRegistrationErrorCode.DockerBuildFailed, $"{pin.ContextDir ?? "."}/manifest.json does not exist (ManifestNotFound).");
        if (!File.Exists(Path.Combine(dir, "Dockerfile"))) throw new ClassRegistrationException(ClassRegistrationErrorCode.DockerBuildFailed, $"{pin.ContextDir ?? "."}/Dockerfile does not exist.");
        var manifestJson = await File.ReadAllTextAsync(manifestPath, ct);
        var actions = CheckManifest(manifestJson);

        var image = $"dp-validate/{pin.ClassName}:local";
        if (File.Exists(Path.Combine(dir, "Dockerfile.test")))
        {
            Console.WriteLine($"         building and running {pin.ContextDir ?? "."}/Dockerfile.test ...");
            await Must(Shell.RunAsync("docker", ["build", "-q", "-f", Path.Combine(dir, "Dockerfile.test"), "-t", image + "-test", dir], null, ct), ClassRegistrationErrorCode.TestsFailed, "the build of Dockerfile.test failed");
            await Must(Shell.RunAsync("docker", ["run", "--rm", image + "-test"], null, ct), ClassRegistrationErrorCode.TestsFailed, "the class tests (Dockerfile.test) failed");
        }

        Console.WriteLine($"         building {pin.ClassName} ...");
        await Must(Shell.RunAsync("docker", ["build", "-q", "-t", image, dir], null, ct), ClassRegistrationErrorCode.DockerBuildFailed, "docker build failed");
        Images[pin.ClassName] = image;
        return new RegisteredClassResult(pin.ClassName, pin.ClassName, image, actions, manifestJson, false);
    }

    private static List<string> CheckManifest(string json)
    {
        JsonObject root;
        try { root = JsonNode.Parse(json) as JsonObject ?? throw new JsonException("not an object"); }
        catch (JsonException ex) { throw new ClassRegistrationException(ClassRegistrationErrorCode.ManifestInvalid, $"manifest.json is not valid JSON: {ex.Message}"); }
        var problems = new List<string>();
        foreach (var key in new[] { "name", "version", "description", "type", "actions" })
            if (root[key] is null) problems.Add($"'{key}' is missing");
        if (root["description"]?.ToString() is { Length: > 200 } d) problems.Add($"'description' has {d.Length} characters; at most 200");
        var actions = (root["actions"] as JsonObject)?.Select(p => p.Key).ToList() ?? [];
        foreach (var required in new[] { "execute", "terminate" })
            if (!actions.Contains(required)) problems.Add($"action '{required}' is missing (ProcMon requires it)");
        if (problems.Count > 0) throw new ClassRegistrationException(ClassRegistrationErrorCode.ManifestInvalid, "manifest.json: " + string.Join("; ", problems));
        return actions;
    }

    private static async Task Must(Task<(int Code, string Output)> run, ClassRegistrationErrorCode code, string message)
    {
        var (exit, output) = await run;
        if (exit != 0) throw new ClassRegistrationException(code, $"{message}:\n{Shell.Tail(output, 40)}");
    }
}

/// <summary>Runs one class action as ProcMon does: one JSON line on stdin, JSON lines back on stdout until a result or an error.</summary>
public class DockerClassRunner(DockerClassRegistrar registrar) : IClassRunner
{
    public async Task<ClassRunResult> RunAsync(ClassRunRequest request, CancellationToken ct)
    {
        var image = registrar.Images[request.ClassName];
        var executionId = Guid.NewGuid().ToString();
        var input = JsonNode.Parse(request.ParametersJson) as JsonObject ?? [];
        input["_action"] = request.Action;
        input["_meta"] = new JsonObject { ["executionId"] = executionId };

        var psi = new ProcessStartInfo("docker", ["run", "-i", "--rm", "-e", "LOG_LEVEL=Info", "-e", $"EXECUTION_ID={executionId}", image])
        { RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true };
        using var process = Process.Start(psi)!;
        var stderr = process.StandardError.ReadToEndAsync(ct);
        await process.StandardInput.WriteLineAsync(input.ToJsonString());
        await process.StandardInput.FlushAsync(ct);

        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(TimeSpan.FromMinutes(10));
        try
        {
            while (await process.StandardOutput.ReadLineAsync(timeout.Token) is { } line)
            {
                JsonObject? message;
                try { message = JsonNode.Parse(line) as JsonObject; } catch (JsonException) { continue; }
                switch (message?["type"]?.ToString())
                {
                    case "result":
                        process.StandardInput.Close();
                        await process.WaitForExitAsync(timeout.Token);
                        return new ClassRunResult(ClassRunOutcome.Completed, message["data"]?.DeepClone(), null, null);
                    case "error":
                        process.StandardInput.Close();
                        await process.WaitForExitAsync(timeout.Token);
                        return new ClassRunResult(ClassRunOutcome.Failed, message["data"]?.DeepClone(), message["code"]?.ToString(), message["message"]?.ToString());
                }
            }
        }
        catch (OperationCanceledException)
        {
            process.Kill(true);
            return new ClassRunResult(ClassRunOutcome.TimedOut, null, null, "no result within 10 minutes");
        }

        await process.WaitForExitAsync(CancellationToken.None);
        return new ClassRunResult(ClassRunOutcome.Failed, null, "no_result", $"the class exited ({process.ExitCode}) without a result line. stderr:\n{Shell.Tail(await stderr, 20)}");
    }
}

/// <summary>Runs the data contract with datacontract-cli (the tool of the platform's contract-test class) as the dataset's read-only role.</summary>
public class DockerContractTestRunner(DatasetOptions datasets, string network, string image) : IContractTestRunner
{
    public async Task<ContractTestResult> RunAsync(string contractYaml, string datasetSchema, CancellationToken ct)
    {
        var role = DatasetNames.RoRole(datasetSchema);
        var input = new JsonObject
        {
            ["_action"] = "execute", ["contractYaml"] = contractYaml, ["username"] = role, ["password"] = RolePasswords.For(role, datasets.RolePasswordPepper),
        };
        var psi = new ProcessStartInfo("docker", ["run", "-i", "--rm", "--network", network, image])
        { RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true };
        using var process = Process.Start(psi)!;
        var stderr = process.StandardError.ReadToEndAsync(ct);
        await process.StandardInput.WriteLineAsync(input.ToJsonString());
        process.StandardInput.Close();
        var output = await process.StandardOutput.ReadToEndAsync(ct);
        await process.WaitForExitAsync(ct);
        foreach (var line in output.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            if (JsonNode.Parse(line) is not JsonObject message) continue;
            if (message["type"]?.ToString() == "error") throw new ContractTestUnavailableException($"{message["code"]}: {message["message"]}");
            if (message["type"]?.ToString() != "result") continue;
            var data = message["data"]!;
            var checks = (data["checks"] as JsonArray ?? []).OfType<JsonObject>().Select(c => new ContractCheck(
                c["name"]?.ToString() ?? "?",
                c["result"]?.ToString()?.ToLowerInvariant() switch
                {
                    "passed" => ContractCheckResult.Passed, "failed" => ContractCheckResult.Failed, "warning" => ContractCheckResult.Warning,
                    "error" => ContractCheckResult.Error, _ => ContractCheckResult.Unknown,
                },
                c["reason"]?.ToString())).ToList();
            return new ContractTestResult(data["passed"]?.GetValue<bool>() == true, checks);
        }
        throw new ContractTestUnavailableException($"the contract test returned no result. stderr:\n{Shell.Tail(await stderr, 20)}");
    }
}

public static class Shell
{
    public static string RepoUrl(string org, string repo, string token) =>
        string.IsNullOrEmpty(token) ? $"https://github.com/{org}/{repo}.git" : $"https://x-access-token:{token}@github.com/{org}/{repo}.git";

    public static string Tail(string text, int lines) => string.Join('\n', text.Split('\n').TakeLast(lines));

    public static async Task<(int Code, string Output)> RunAsync(string file, IEnumerable<string> arguments, string? dir, CancellationToken ct)
    {
        var psi = new ProcessStartInfo(file, arguments) { RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = dir ?? "" };
        using var process = Process.Start(psi)!;
        var output = new StringBuilder();
        var err = process.StandardError.ReadToEndAsync(ct);
        output.Append(await process.StandardOutput.ReadToEndAsync(ct));
        await process.WaitForExitAsync(ct);
        output.Append(await err);
        return (process.ExitCode, output.ToString());
    }
}
