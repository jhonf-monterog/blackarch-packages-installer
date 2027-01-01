"""The mode without bubblewrap: the tool runs with variables that point into its environment."""
import os
import re

from state import env_dir, read_meta, short_version, versions_in

# Arch puts Perl scripts in directories of their own
BIN_DIRS = ("/usr/bin", "/usr/bin/vendor_perl", "/usr/bin/site_perl")
FIXED_PATH = re.compile(r"/(?:opt|usr/share|usr/lib|usr/bin)/[A-Za-z0-9._+-]+")


def write_sitecustomize(base, final, vers):
    """Python loads the environment's libraries (.pth files included)."""
    if "python" not in vers:
        return
    short = short_version(vers["python"])
    site = f"/usr/lib/python{short}/site-packages"
    d = os.path.join(base, "python")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "sitecustomize.py"), "w", encoding="utf-8") as f:
        # PYTHONPATH is also read by the environment's python2: only for this Python 3
        f.write("import sys\n"
                f"if '%d.%d' % sys.version_info[:2] == {short!r}:\n"
                "    import site\n"
                f"    site.addsitedir({os.path.join(final, 'root') + site!r})\n")


def launchers(root):
    """(name, text) of the scripts in the usr/bin of ROOT."""
    for directory in BIN_DIRS:
        folder = root + directory
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            file = os.path.join(folder, name)
            if not os.path.isfile(file) or os.path.getsize(file) > 65536:
                continue
            with open(file, "rb") as f:
                data = f.read()
            try:
                if data.startswith(b"#!"):
                    yield name, data.decode("utf-8")
            except UnicodeDecodeError:
                continue


def write_fallback_bin(base, root, final):
    """Copies of the usr/bin launchers whose fixed paths (/opt/x, /usr/share/x, /usr/lib/x,
    /usr/bin/x) only exist in the environment, with those paths pointing into the environment
    (e.g. "exec python /opt/sqlmap/sqlmap.py", or "#!/usr/bin/python2", which is only there)."""
    out = os.path.join(base, "bin-no-bwrap")
    for name, text in launchers(root):
        new = FIXED_PATH.sub(lambda m: os.path.join(final, "root") + m[0]
                             if os.path.exists(root + m[0]) and not os.path.exists(m[0]) else m[0], text)
        if new != text:
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                f.write(new)
            os.chmod(os.path.join(out, name), 0o755)


def env_vars(pkg, root, base_env):
    """BASE_ENV with the variables that make the interpreters look into the environment."""
    meta = read_meta(pkg) or {}
    vers = versions_in(meta.get("interpreters", ""))
    env = dict(base_env)

    def prepend(var, *paths):
        paths = [p for p in paths if os.path.isdir(p)]
        if paths:
            env[var] = ":".join([*paths, *filter(None, [env.get(var)])])

    prepend("PATH", os.path.join(env_dir(pkg), "bin-no-bwrap"), *(root + d for d in BIN_DIRS))
    prepend("LD_LIBRARY_PATH", root + "/usr/lib")
    if "python" in vers:
        prepend("PYTHONPATH", os.path.join(env_dir(pkg), "python"))
    if "perl" in vers:
        prepend("PERL5LIB", root + "/usr/share/perl5/vendor_perl", root + f"/usr/lib/perl5/{vers['perl']}/vendor_perl")
    if "ruby" in vers:
        gems = f"/usr/lib/ruby/gems/{vers['ruby']}.0"
        prepend("GEM_PATH", root + gems, gems)
    return env
