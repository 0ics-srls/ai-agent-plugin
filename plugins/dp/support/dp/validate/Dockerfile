# The validator image: the Data Platform Host image (its assemblies ARE the checks) plus this small driver and the docker CLI.
#   docker build --build-arg DP_API_IMAGE=<registry>/dataplatform-api:<version> -t dp-validate:<version> .
ARG DP_API_IMAGE=localhost/dataplatform/dataplatform-api:1.0.0

FROM ${DP_API_IMAGE} AS host

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
COPY --from=host /app /host
WORKDIR /src
COPY DpValidate.csproj Program.cs ./
RUN dotnet build DpValidate.csproj -c Release -o /out -p:HostDir=/host

FROM docker:27-cli AS docker

FROM ${DP_API_IMAGE}
COPY --from=docker /usr/local/bin/docker /usr/local/bin/docker
COPY --from=build /out/DpValidate.dll /out/DpValidate.runtimeconfig.json /app/
WORKDIR /app
ENTRYPOINT ["dotnet", "/app/DpValidate.dll"]
