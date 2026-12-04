import sys

import detect
from proc import serve

if __name__ == "__main__":
    sys.exit(serve({"spec": detect.spec, "check": detect.check, "run": detect.run}))
