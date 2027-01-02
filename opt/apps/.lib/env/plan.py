"""What goes into the environment of a package and what goes into the system."""
import re

from config import ENV_INTERPRETERS, INTERPRETERS, RUNTIMES
from fixes import FIXED

LANG_NAME = re.compile(r"^(python|python2|perl|ruby|node|haskell)-")


class Plan:
    def __init__(self, repos, pkg):
        self.repos, self.pkg = repos, pkg
        self.interp_closure = repos.runtime_closure(INTERPRETERS)
        self.runtimes_closure = repos.runtime_closure(RUNTIMES)
        self._memo = {}
        self.closure = repos.closure([pkg])
        self.isolated = self.is_lang(pkg) or pkg in FIXED
        if self.isolated:
            # a package with a fix goes in too: its fix only runs inside an environment, and
            # pacman does not install it in the system (hcxtools, which hashcatch needs)
            self.env = sorted(p for p in self.closure if p == pkg or p in FIXED or self.is_lang(p))
        else:
            self.env = []
        self.system = sorted(self.closure - set(self.env))
        self.interpreters = sorted(i for i in INTERPRETERS + RUNTIMES if i in self.closure)
        self.languages = sorted(i for i in INTERPRETERS + RUNTIMES + ENV_INTERPRETERS if i in self.closure)

    def is_lang(self, p, stack=frozenset()):
        """A Python, Perl, Ruby, Node or Haskell library, or a package that runs
        Python, Perl or Ruby or uses one of those libraries. The system interpreters
        and runtimes are excluded, and what they need (python2 is not one of them:
        it goes into the environment)."""
        if p in self.interp_closure:
            return False
        if p in self.runtimes_closure and not re.match(r"^(python|python2|perl|ruby)-", p):
            return False
        if p in self._memo:
            return self._memo[p]
        if p in ENV_INTERPRETERS or LANG_NAME.match(p):
            self._memo[p] = True
            return True
        if p in stack:
            return False
        r = any(d in INTERPRETERS or self.is_lang(d, stack | {p}) for d in self.repos.deps(p))
        self._memo[p] = r
        return r
