import sys

import fetch
from proc import serve

if __name__ == "__main__":
    sys.exit(serve({"spec": fetch.spec, "check": fetch.check, "run": fetch.run}))
