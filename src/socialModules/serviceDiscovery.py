import ast
import logging
from pathlib import Path

import socialModules


SET_TARGETS = frozenset({"posts", "drafts", "favs", "messages", "queue", "search"})
SPECIAL_SERVICES = ("cache", "direct")


def _expected_module_name(service):
    """Return the module/class name matching configMod.getModule conventions."""
    if not service:
        return ""
    if any(c.isupper() for c in service[1:]):
        return f"module{service[0].upper()}{service[1:]}"
    return f"module{service.capitalize()}"


def _extract_service_target(method_name, prefix):
    """Extract normalized action target from a set* or publish* method name."""
    api_prefix = f"{prefix}Api"
    if method_name.startswith(api_prefix):
        return method_name[len(api_prefix) :].lower()
    if method_name.startswith(prefix):
        return method_name[len(prefix) :].lower()
    return ""


def _is_service_method(method_name):
    """Return True if method_name is a recognized source or publish endpoint."""
    set_target = _extract_service_target(method_name, "set")
    if set_target in SET_TARGETS:
        return True
    if method_name.startswith("publishApi"):
        pub_target = _extract_service_target(method_name, "publish")
        return bool(pub_target) and pub_target != "image"
    return False


def _is_service_module(file_path, raw_name):
    """Check via AST that module<Service> exists and exposes service methods."""
    expected_class = _expected_module_name(raw_name)
    tree = ast.parse(
        file_path.read_text(encoding="utf-8"),
        filename=str(file_path),
    )
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == expected_class:
            return any(
                _is_service_method(member.name)
                for member in node.body
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
            )
    return False


class ServiceDiscovery:
    """Discover social service modules and inspect their capabilities."""

    def __init__(self, package=None, module_loader=None, logger=None):
        self.package = package or socialModules
        self.module_loader = module_loader
        self.logger = logger or self._default_logger
        self._set_cache = {}
        self._publish_cache = {}

    @staticmethod
    def _default_logger(message, level=2, print_to_console=False):
        if level == 1:
            logging.info(message)
        elif level == 2:
            logging.debug(message)
        elif level == 3:
            logging.warning(message)

    def _log(self, message, level=2):
        self.logger(message, level, False)

    def discover(self, indent=""):
        """Return special, regular, and other social service modules."""
        self._log(f"{indent} Start getServices")
        pkg_dir = Path(self.package.__file__).resolve().parent
        self._log(f"{indent}  Path {pkg_dir}")

        special = list(SPECIAL_SERVICES)
        special_lower = {service.lower() for service in special}
        regular = []
        other = []

        for file_path in sorted(pkg_dir.glob("module*.py")):
            if not file_path.is_file():
                continue
            raw_name = file_path.stem[len("module") :]
            if (
                not raw_name
                or raw_name.startswith("_")
                or raw_name.lower() in special_lower
            ):
                continue
            if _is_service_module(file_path, raw_name):
                regular.append(raw_name[0].lower() + raw_name[1:])
            else:
                other.append(raw_name[0].lower() + raw_name[1:])

        self._log(f"{indent} End getServices")
        return {"special": special, "regular": regular, "other": other}

    def _inspect_methods(self, service, cache, extractor, indent=""):
        if service in cache:
            self._log(f"{indent} Service {service} cached")
            return list(cache[service])

        if not service:
            return []

        if self.module_loader is None:
            raise RuntimeError("ServiceDiscovery requires a module_loader")
        service_module = self.module_loader(service, indent)
        if service_module is None:
            return []

        methods = []
        for method in dir(service_module):
            if method.startswith("__"):
                continue
            entry = extractor(service_module, method)
            if entry and entry not in methods:
                methods.append(entry)

        cache[service] = methods
        return list(methods)

    def set_methods(self, service, indent=""):
        """Return available ('set', target) tuples for the given service."""
        self._log(f"{indent} Service {service} checking set methods")
        expected_mod = _expected_module_name(service)

        def extract_set(service_module, method):
            if "set" not in method:
                return None
            if "Api" in method:
                target = _extract_service_target(method, "set")
            else:
                try:
                    member = getattr(service_module, method, None)
                except Exception:
                    return None
                member_mod = getattr(member, "__module__", "")
                is_own = member_mod == expected_mod or member_mod.endswith(
                    f".{expected_mod}"
                )
                target = _extract_service_target(method, "set") if is_own else ""
            if target and target in SET_TARGETS:
                return ("set", target)
            return None

        return self._inspect_methods(service, self._set_cache, extract_set, indent)

    def publish_methods(self, service, indent=""):
        """Return available ('publish', target) tuples for the given service."""
        self._log(f"{indent} Start Checking service publish methods")

        def extract_publish(_service_module, method):
            if "publishApi" not in method:
                return None
            target = _extract_service_target(method, "publish")
            if target and target != "image":
                self._log(f"{indent} Service target: {target}")
                return ("publish", target)
            return None

        return self._inspect_methods(
            service, self._publish_cache, extract_publish, indent
        )
