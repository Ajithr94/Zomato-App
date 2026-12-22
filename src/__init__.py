import sys

if sys.version_info < (3, 11):
    raise RuntimeError(
        "This project needs Python 3.11 or newer, but is running on "
        + sys.version.split()[0]
        + ". Use the project environment: .venv\\Scripts\\python.exe"
    )
