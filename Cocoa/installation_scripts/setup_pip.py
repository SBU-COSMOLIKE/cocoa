"""Run pip without the retired NVIDIA index pypi.ngc.nvidia.com.

On NFS or GPFS (COCOA_NFS_INSTALL=1), add --no-compile to install calls so pip
does not compile modules in .local, and run pip with PYTHONDONTWRITEBYTECODE=1
and no PYTHONPYCACHEPREFIX. Wheels are installed unchanged: a .pyc file that a
wheel ships is part of the package and stays. For a new environment,
--bootstrap-cocoa installs the pip and setuptools wheels that ship with Python
into a new .local (setup_cocoa.sh does this once).

For install and download, when pip's extra indexes include that host, it sets
PIP_EXTRA_INDEX_URL to the other ones in its own environment. It then replaces itself
with python -m pip and the same arguments, so pip inherits the variable. Other indexes,
pip's configuration files and the calling shell stay as they are.
"""

import os
import sys
from urllib.parse import urlsplit


def bootstrap():
    """Install the pip and setuptools wheels shipped with Python into a new .local.

    On NFS or GPFS, setup_cocoa.sh creates the venv without pip: python -m venv
    would compile pip and setuptools into .pyc files inside .local. This
    function then installs the same wheels offline with --no-compile. It runs
    only inside a new private environment, marked by .bootstrap_pending, which
    setup_cocoa.sh removes after success; an interrupted bootstrap can
    therefore run again.

    The wheels come from the first place that holds exactly one pip wheel:
    Python's WHEEL_PKG_DIR, ensurepip's bundled folder, or
    /usr/share/python-wheels. pip settings of the user (PIP_* variables and
    configuration files) are kept out, so the result is the same in every
    shell.

    Raises:
      SystemExit with a message when the environment is not a new private
      one, no unique pip wheel or more than one setuptools wheel is found, or
      the installed pip or activation script is missing or lies outside .local.
    """
    import importlib
    import shutil
    import subprocess
    import sysconfig
    import tempfile
    from importlib import resources
    from pathlib import Path

    prefix = Path(sys.prefix)
    private = prefix.resolve() != Path(sys.base_prefix).resolve()
    if not private or not (prefix / ".bootstrap_pending").is_file():
        sys.exit("Expected a new private Python environment")
    locations = [sysconfig.get_config_var("WHEEL_PKG_DIR"),
                 resources.files("ensurepip") / "_bundled", "/usr/share/python-wheels"]
    for directory in locations:
        if directory:
            pip = list(Path(directory).glob("pip-*.whl"))
            if len(pip) == 1:
                break
    else:
        sys.exit("Cannot locate a unique pip wheel supplied by Python")
    setup = list(Path(directory).glob("setuptools-*.whl"))
    if len(setup) > 1:
        sys.exit("Multiple bundled setuptools wheels found")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PIP_")}
    env.pop("ENSUREPIP_OPTIONS", None)
    env["PIP_CONFIG_FILE"] = os.devnull
    with tempfile.TemporaryDirectory() as tmp:
        # Copies in a private temporary folder; shutil.copyfile returns the
        # copy's path. Python can run pip straight from the pip wheel, because a
        # wheel is a zip file and <wheel>/pip names the pip package inside it.
        wheels = []
        for wheel in pip + setup:
            target = Path(tmp) / wheel.name
            shutil.copyfile(src=wheel, dst=target)
            wheels.append(target)
        command = [
            sys.executable, "-IB", str(wheels[0] / "pip"), "--isolated",
            "install", "--no-compile", "--no-index", "--no-cache-dir",
            "--no-deps", "--ignore-installed", "--disable-pip-version-check",
            "--prefix", str(prefix),
        ]
        command.extend(wheels)
        subprocess.run(args=command, env=env, check=True)
    importlib.invalidate_caches()
    # The pip that this Python now imports must be the new one in .local
    import pip as installed
    if not Path(installed.__file__).resolve().is_relative_to(prefix.resolve()):
        sys.exit("pip loaded from outside the private Python environment")
    if not (prefix / "bin/pip").is_file() or not (prefix / "bin/activate").is_file():
        sys.exit("Missing pip or activation script")


def is_ngc_index(url):
    """Return True when url points to the retired NVIDIA index pypi.ngc.nvidia.com.

    Only http and https URLs count. urlsplit gives the host in lower case, and a
    trailing dot is ignored. A URL that urlsplit cannot read counts as another
    index.

    Arguments:
      url = one extra-index URL from pip's settings
    """
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
    except ValueError:
        return False
    if parsed.scheme not in ("https", "http"):
        return False
    return "pypi.ngc.nvidia.com" == host.rstrip(".")


def filter_extra_indexes(command):
    """Drop the retired NVIDIA index from pip's extra indexes for this pip call.

    Reads the extra indexes that pip would use for command, from its
    configuration files and PIP_EXTRA_INDEX_URL. When the NVIDIA index is among
    them, sets PIP_EXTRA_INDEX_URL to the others, which pip then reads in place
    of the configured list, also in the pip processes that this one starts.
    When pip's internals cannot be read, nothing changes.

    Arguments:
      command = "install", "download" or "wheel"
    """
    try:
        from pip._internal.commands import create_command

        indexes = create_command(command).parser.get_default_values().extra_index_urls
    except (ImportError, AttributeError):
        return

    keep = [url for url in indexes if not is_ngc_index(url)]
    if len(keep) != len(indexes):
        # " ".join gives "url1 url2". pip ignores an empty value, so `or " "` puts one
        # space when no URL is left. pip splits that space into an empty list.
        os.environ["PIP_EXTRA_INDEX_URL"] = " ".join(keep) or " "


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--bootstrap-cocoa"]:
        bootstrap()
        sys.exit(0)
    # On NFS or GPFS, pip gets --no-compile, and any build step that pip runs
    # inherits PYTHONDONTWRITEBYTECODE=1 and no cache prefix. Files inside a
    # wheel, .pyc files included, are still installed as they are.
    command = None
    if args:
        command = args[0]
    if "1" == os.environ.get("COCOA_NFS_INSTALL") and "install" in args:
        from pip._internal.cli.main_parser import parse_command
        from pip._internal.exceptions import PipError

        try:
            command, options = parse_command(args=args)
        except PipError:
            command = None
        if "install" == command:
            # pip 24.0 reads PIP_NO_COMPILE=1 as "compile".
            position = args.index(command)
            args.insert(position + 1, "--no-compile")
            os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
            os.environ.pop("PYTHONPYCACHEPREFIX", None)
    if command in ("install", "download") and "--no-index" not in args:
        filter_extra_indexes(command)
    os.execv(sys.executable, [sys.executable, "-m", "pip"] + args)
