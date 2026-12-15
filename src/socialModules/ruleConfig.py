import configparser
import logging
import os

from socialModules.configMod import CONFIGDIR, logMsg


class ConfigError(Exception):
    """Custom exception for configuration errors."""


class RuleConfigParser:
    """Load configuration files and orchestrate rule construction."""

    def __init__(self, owner):
        self.owner = owner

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
                owner._process_section(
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

        owner._finalize_rules(
            config,
            services,
            sources,
            sources_available,
            more,
            destinations,
            rules_new,
        )
        owner.more = rule_metadata
        owner._set_available_and_rules(rules_new, more)
        owner.indentLess()
        logMsg("End Checking rules", 1, 2)
        logMsg(f"Rules: {rules_new}", 2, False)
