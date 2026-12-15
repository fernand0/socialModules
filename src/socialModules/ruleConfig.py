import configparser
import logging
import os

from socialModules.configMod import CONFIGDIR, logMsg


class ConfigError(Exception):
    """Custom exception for configuration errors."""


class RuleConfigParser:
    """Load configuration files and orchestrate rule construction."""

    def __init__(self, owner, module_loader=None):
        self.owner = owner
        self.module_loader = module_loader

    def process_sources(
        self,
        section,
        config,
        services,
        url,
        section_metadata,
        sources,
        sources_available,
        more,
    ):
        owner = self.owner
        source_tuple = None
        service_name = None
        api = None
        section_service_name = config[section].get("service")

        if not section_service_name:
            logMsg(
                f"ERROR: No 'service' defined in section [{section}]",
                3,
                owner.args.verbose,
            )
        else:
            for service in (*services["regular"], "cache"):
                if service.lower() == section_service_name.lower():
                    service_name = service
                    break

        if section_service_name and not service_name:
            logMsg(
                f"ERROR: Service '{section_service_name}' "
                "not found in regular services",
                3,
                owner.args.verbose,
            )
        elif service_name:
            api = self.module_loader(service_name, owner.indent)
            if api is None:
                logMsg(
                    f"ERROR: Could not initialize service '{service_name}' "
                    f"for section [{section}]",
                    3,
                    owner.args.verbose,
                )
            else:
                api.setUrl(url)
                if service_name in config[section]:
                    api.setService(
                        service_name,
                        config.get(section, service_name),
                    )
                    api.setNick(config[section][service_name])
                else:
                    api.setNick()

                owner.indentPlus()
                methods = owner.hasSetMethods(service_name)
                desired_posts_type = section_metadata.get("posts")
                for method_action, method_target in methods:
                    if not isinstance(method_action, str) or not isinstance(
                        method_target, str
                    ):
                        logMsg(
                            f"WARNING: Unexpected method in {service_name}: "
                            f"{method_action, method_target}",
                            2,
                            owner.args.verbose,
                        )
                        continue

                    if desired_posts_type:
                        if desired_posts_type == method_target:
                            source_tuple = (
                                service_name,
                                method_action,
                                api.getNick(),
                                method_target,
                            )
                            break
                    else:
                        source_tuple = (
                            service_name,
                            method_action,
                            api.getNick(),
                            method_target,
                        )
                        break

                if source_tuple:
                    if source_tuple not in sources:
                        sources.add(source_tuple)
                        more.append(section_metadata)
                else:
                    logMsg(
                        f"WARNING: No suitable source method found for "
                        f"service '{service_name}' with posts type "
                        f"'{desired_posts_type}' in section [{section}]",
                        2,
                        owner.args.verbose,
                    )
                    sources_available.add(None)

                owner.indentLess()
                logMsg(
                    f"{owner.indent} Service: {service_name}",
                    1,
                    owner.args.verbose,
                )

        return source_tuple, service_name, api

    def process_destinations(
        self,
        section,
        config,
        service,
        services,
        from_service,
        section_metadata,
        api,
        destinations,
        temp_rules,
        rule_metadata,
        implicit_rules,
    ):
        owner = self.owner
        has_special = False
        for service_name in services["special"]:
            to_append = ""
            if service_name in config.options(section):
                values = config.get(section, service_name).split("\n")
                for value in values:
                    nick = (
                        config.get(section, value)
                        if value in config[section]
                        else api.getNick() if api else ""
                    )
                    url = "posts" if service_name == "direct" else None
                    to_append = (service_name, url, value, nick)
                    if to_append not in destinations:
                        if "service" not in to_append:
                            destinations.add(to_append)
                    if to_append:
                        if from_service not in rule_metadata:
                            rule_metadata[from_service] = section_metadata
                        if from_service in temp_rules:
                            if to_append not in temp_rules[from_service]:
                                temp_rules[from_service].append(to_append)
                        else:
                            temp_rules[from_service] = [to_append]
                        if service_name == "cache":
                            has_special = True

        owner.indentPlus()
        for destination_service in services["regular"]:
            if (
                destination_service in ("cache", "xmlrpc")
                or (from_service and destination_service == from_service[0])
            ):
                continue
            to_append = ""
            if destination_service in config.options(section):
                logMsg(
                    f"{owner.indent} Service {service} -> "
                    f"{destination_service} checking ",
                    2,
                    False,
                )
                methods = owner.hasPublishMethod(destination_service)
                for method in methods:
                    if not isinstance(method, tuple) or len(method) != 2:
                        logMsg(
                            f"WARNING: Unexpected method in {destination_service}: "
                            f"{method}",
                            2,
                            owner.args.verbose,
                        )
                        continue
                    method_target = method[1] if method[1] else "post"
                    to_append = (
                        "direct",
                        method_target,
                        destination_service,
                        config.get(section, destination_service),
                    )
                    if to_append not in destinations:
                        destinations.add(to_append)
                    if to_append:
                        if has_special:
                            nick = f"{to_append[2]}@{to_append[3]}"
                            cache_source = (
                                "cache",
                                (from_service[0], from_service[2]),
                                nick,
                                "posts",
                            )
                            implicit_rules.append((cache_source, to_append))
                            if cache_source not in rule_metadata:
                                rule_metadata[cache_source] = section_metadata
                            if cache_source in temp_rules:
                                if to_append not in temp_rules[cache_source]:
                                    temp_rules[cache_source].append(to_append)
                            else:
                                temp_rules[cache_source] = [to_append]
                        elif not (
                            from_service[2] != to_append[3]
                            and from_service[3][:-1] != to_append[1]
                        ):
                            if from_service not in rule_metadata:
                                rule_metadata[from_service] = section_metadata
                            if from_service in temp_rules:
                                if to_append not in temp_rules[from_service]:
                                    temp_rules[from_service].append(to_append)
                            else:
                                temp_rules[from_service] = [to_append]
        owner.indentLess()

    def process_rule_keys(
        self, section_metadata, services, from_service, rules_new, rule_metadata
    ):
        owner = self.owner
        logMsg(f"{owner.indent} Processing services in more", 2, False)
        owner.indentPlus()
        logMsg(f"{owner.indent} section_metadata: {section_metadata}", 2, False)
        owner.indentPlus()
        origin = None
        destination = None
        for key in section_metadata.keys():
            service = section_metadata[key] if key == "service" else key
            if not origin:
                if service in services["special"]:
                    logMsg(f"{owner.indent} Service {service} special", 2, False)
                    origin = service
                elif service in services["regular"]:
                    logMsg(f"{owner.indent} Service {service} regular", 2, False)
                    origin = service
                else:
                    logMsg(
                        f"{owner.indent} Service {service} not interesting",
                        2,
                        False,
                    )
                continue

            logMsg(f"{owner.indent} Service {service} not orig", 2, False)
            if key not in services["special"] and key not in services["regular"]:
                continue
            if key in ("cache", "direct"):
                destination = key
            elif owner.hasPublishMethod(key):
                if not destination:
                    destination = "direct"
                destination_rule_new = ""
                if destination == "direct":
                    destination_rule = (
                        destination,
                        "post",
                        key,
                        section_metadata.get(key, ""),
                    )
                else:
                    destination_rule = (
                        destination,
                        section_metadata.get("url", ""),
                        key,
                        section_metadata.get(key, ""),
                    )
                    destination_rule_new = (
                        destination,
                        section_metadata.get("service", ""),
                        ("direct", "post", key, section_metadata.get(key, "")),
                        section_metadata.get("url", ""),
                    )
                    from_cache_new = (
                        "cache",
                        section_metadata.get("service", ""),
                        ("direct", "post", key, section_metadata.get(key, "")),
                        section_metadata.get("url", ""),
                    )
                    destination_rule_cache = (
                        "direct",
                        "post",
                        key,
                        section_metadata.get(key, ""),
                    )
                    if from_cache_new and destination_rule_cache:
                        if from_cache_new not in rules_new:
                            rules_new[from_cache_new] = []
                        rules_new[from_cache_new].append(destination_rule_cache)
                        rule_metadata[from_cache_new] = section_metadata

                owner.indentPlus()
                logMsg(
                    f"{owner.indent} Rule: {origin} -> {key}({destination})",
                    2,
                    False,
                )
                owner.indentPlus()
                logMsg(f"{owner.indent} from Srv: {from_service}", 2, False)
                logMsg(
                    f"{owner.indent} dest Rule: {destination_rule}",
                    2,
                    False,
                )
                owner.indentLess()
                owner.indentLess()

                channels = (
                    section_metadata["channel"].split(",")
                    if "channel" in section_metadata
                    else ["set"]
                )
                for channel in channels:
                    if from_service and (destination_rule_new or destination_rule):
                        source = (
                            from_service[0],
                            channel,
                            from_service[2],
                            from_service[3],
                        )
                        if source not in rules_new:
                            rules_new[source] = []
                        rules_new[source].append(
                            destination_rule_new or destination_rule
                        )
                        rule_metadata[source] = dict(section_metadata)
                        if channel != "set":
                            rule_metadata[source].update(
                                {"posts": channel, "channel": channel}
                            )

        owner.indentLess()
        owner.indentLess()

    def finalize_rules(
        self,
        config,
        services,
        sources,
        sources_available,
        more,
        destinations,
        rules_new,
    ):
        owner = self.owner
        for source in sources_available:
            if source:
                if source not in rules_new:
                    rules_new[source] = []
                if source not in sources:
                    sources.add(source)
                    more.append({})

        logMsg(f"Srcs: {list(sources)}", 2, owner.args.verbose)
        logMsg(f"SrcsA: {list(sources_available)}", 2, owner.args.verbose)
        owner.indent = f"{owner.indent} Destinations:"
        for destination in destinations:
            if not isinstance(destination, tuple) or len(destination) < 4:
                logMsg(
                    f"WARNING: Unexpected destination: {destination}",
                    2,
                    owner.args.verbose,
                )
                continue
            if destination[0] == "direct":
                service = destination[2]
                for method in owner.hasSetMethods(service):
                    if not isinstance(method, tuple) or len(method) != 2:
                        logMsg(
                            f"WARNING: Unexpected method in {service}: {method}",
                            2,
                            owner.args.verbose,
                        )
                        continue
                    source = (service, "set", destination[3], method[1])
                    if source[:4] not in sources:
                        sources.add(source[:4])
                        more.append({})
            elif destination[0] == "cache":
                source = (
                    destination[0],
                    "set",
                    (destination[1], (destination[2], destination[3])),
                    "posts",
                    destination[4] if len(destination) > 4 else 0,
                    1,
                )
                if source[:4] not in sources:
                    sources.add(source[:4])
                    more.append({})

        owner._srcs = list(sources)
        owner._srcsA = list(sources_available)
        owner._dsts = list(destinations)

    def set_available_and_rules(self, rules_new, more):
        owner = self.owner
        available = {}
        my_keys = {}
        my_ini_keys = []
        for index, source in enumerate(rules_new.keys()):
            if not source:
                continue
            section_name = owner.getNameRule(source)
            ini_key, _name_key = owner.getIniKey(
                section_name.upper(), my_keys, my_ini_keys
            )
            if ini_key not in available:
                available[ini_key] = {
                    "name": section_name,
                    "data": [],
                    "social": [],
                }
            more_i = (
                more[index]
                if index < len(more) and isinstance(more[index], dict)
                else {}
            )
            available[ini_key]["data"].append(
                {"src": source, "more": more_i}
            )

        owner.available = available
        owner.availableList = [
            f"{key}) {available[key]['name']}: {len(available[key]['data'])}"
            for key in available
        ]
        owner.rules = {}
        for key in rules_new:
            if rules_new.get(key):
                owner.rules[key] = rules_new[key]
            else:
                metadata = owner.more.get(key)
                if metadata and metadata.get("hold") == "yes":
                    owner.rules[key] = []

    def process_section(
        self,
        section,
        config,
        services,
        sources,
        sources_available,
        more,
        destinations,
        temp_rules,
        rules_new,
        rule_metadata,
        implicit_rules,
    ):
        owner = self.owner
        required_keys = ["url", "service"]
        section_dict = dict(config.items(section))
        for key in required_keys:
            if key not in section_dict or not section_dict[key].strip():
                raise ConfigError(
                    f"Missing required key '{key}' or it is empty in section [{section}]"
                )

        url = section_dict["url"]
        logMsg(f"{owner.indent} Url: {url}", 1, owner.args.verbose)
        section_metadata = dict(config.items(section))
        section_metadata["section_name"] = section
        to_append, _service, api = self.process_sources(
            section,
            config,
            services,
            url,
            section_metadata,
            sources,
            sources_available,
            more,
        )
        from_service = to_append
        logMsg(f"{owner.indent} We will append: {to_append}", 2, False)
        service = to_append[0] if to_append else None
        posts_type = section_dict.get("posts", "posts")
        owner.indentPlus()
        logMsg(f"{owner.indent} Type: {posts_type}", 2, False)
        if from_service:
            from_service = (
                from_service[0],
                from_service[1],
                from_service[2],
                posts_type,
            )
            if from_service not in rule_metadata:
                rule_metadata[from_service] = section_metadata
            if section_metadata.get("hold") == "yes":
                if from_service not in rules_new:
                    rules_new[from_service] = []

            logMsg(
                f"{owner.indent} Checking actions for {service}",
                1,
                False,
            )
            self.process_destinations(
                section,
                config,
                service,
                services,
                from_service,
                section_metadata,
                api,
                destinations,
                temp_rules,
                rule_metadata,
                implicit_rules,
            )
        self.process_rule_keys(
            section_metadata,
            services,
            from_service,
            rules_new,
            rule_metadata,
        )
        owner.indentLess()

    def parse(self, config_file=None, select=None, strict=True):
        owner = self.owner
        logMsg("Checking rules", 1, 2)
        config = configparser.ConfigParser()
        try:
            if not config_file:
                config_file = ".rssBlogs"
            if os.path.isabs(config_file):
                config_path = config_file
            else:
                config_path = f"{CONFIGDIR}/{config_file}"

            loaded_files = config.read(config_path)
            if not loaded_files:
                raise ConfigError(
                    f"Configuration file not found: {config_path}"
                )
        except Exception as e:
            logMsg(
                f"ERROR: Could not read configuration file: {e}",
                3,
                owner.args.verbose,
            )
            raise ConfigError(f"Could not read configuration file: {e}") from e

        owner.indentPlus()
        services = owner.getServices()
        logging.debug(f"{owner.indent}Services: {services}")

        sources, sources_available, destinations = set(), set(), set()
        more, temp_rules, rules_new, rule_metadata, implicit_rules = (
            [],
            {},
            {},
            {},
            [],
        )
        owner.config_errors = []

        for section in config.sections():
            if select and section != select:
                continue
            logMsg(f" Section: {section}", 1, owner.args.verbose)
            owner.indentPlus()
            owner.indent = f"{owner.indent}{section}>"

            try:
                self.process_section(
                    section,
                    config,
                    services,
                    sources,
                    sources_available,
                    more,
                    destinations,
                    temp_rules,
                    rules_new,
                    rule_metadata,
                    implicit_rules,
                )
            except ConfigError as error:
                logMsg(
                    f"ERROR in section [{section}]: {error}",
                    3,
                    owner.args.verbose,
                )
                raise
            except Exception as error:
                logging.exception("UNEXPECTED ERROR IN section [%s]", section)
                config_error = ConfigError(
                    f"Unexpected error in section [{section}]: {error}"
                )
                owner.config_errors.append(config_error)
                logMsg(str(config_error), 3, owner.args.verbose)
                if strict:
                    raise config_error from error
                owner.indent = f"{owner.indent[:-(len(section)+2)]}"
                continue

            owner.indent = f"{owner.indent[:-(len(section)+2)]}"

        self.finalize_rules(
            config,
            services,
            sources,
            sources_available,
            more,
            destinations,
            rules_new,
        )
        owner.more = rule_metadata
        self.set_available_and_rules(rules_new, more)
        owner.indentLess()
        logMsg("End Checking rules", 1, 2)
        logMsg(f"Rules: {rules_new}", 2, False)
