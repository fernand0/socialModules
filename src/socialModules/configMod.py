#!/usr/bin/env python
import importlib
import logging
import os
import shutil
import sys
import threading
import urllib

import click

thread_local = threading.local()

# from PIL import Image

HOME = os.path.expanduser("~")
LOGDIR = HOME + "/usr/var/log"
APPDIR = HOME + "/.mySocial"
CONFIGDIR = APPDIR + "/config"
DATADIR = APPDIR + "/data"
TMPDIR = "/tmp"
WWWDIR = "/var/www/html/img/"
WWWADDRESS = "https://elmundoesimperfecto.com/img/"
NAMEIMG = "instagram.jpg"

FAIL = "Fail!"
OK = "OK"


class ContextFilter(logging.Filter):
    """
    This is a filter which injects the 'nameA' attribute into the log record.
    """

    def filter(self, record):
        record.nameA = getattr(thread_local, "nameA", "") or ""
        return True


# Configure the root logger with both file and console handlers
root_logger = logging.getLogger()
# Set to NOTSET to allow handlers to do the filtering
root_logger.setLevel(logging.NOTSET)

# Create formatter
formatter = logging.Formatter(
    fmt="%(asctime)s [%(filename)-10.10s] %(nameA)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

if not os.path.exists(LOGDIR):
    try:
        os.makedirs(LOGDIR)
    except OSError as e:
        sys.stderr.write(f"Error creating log directory {LOGDIR}: {e}\n")

if os.path.exists(LOGDIR) and not os.access(LOGDIR, os.W_OK):
    sys.stderr.write(f"Error: No write permissions for log directory {LOGDIR}\n")

# Create and configure file handler
file_handler = None
try:
    file_handler = logging.FileHandler(f"{LOGDIR}/rssSocial.log")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(ContextFilter())
except Exception as e:
    sys.stderr.write(f"Error setting up file handler: {e}\n")

# Create and configure console handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.WARNING)
console_handler.setFormatter(formatter)
console_handler.addFilter(ContextFilter())

# Add handlers to root logger
if file_handler is not None:
    root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)


def logMsg(msgLog, log=1, print_to_console=True):
    """
    Log a message with specified log level and optional console printing.

    Args:
        msgLog: Message to log
        log: Logging level (1=info, 2=debug, 3=warning)
        print_to_console: Controls console printing behavior
                         True = print normally
                         2 = print with special formatting (=== lines)
                         False/other falsy = don't print
    """
    # Add thread name to the message before logging (from master branch)
    # if hasattr(thread_local, "nameA") and thread_local.nameA:
    #     msgLog = f"{thread_local.nameA} {msgLog}"

    if log == 1:
        logging.info(msgLog)
    elif log == 2:
        logging.debug(msgLog)
    elif log == 3:
        logging.warning(msgLog)

    # Handle different print_to_console values
    if print_to_console is True:
        print(f"{msgLog}")
    elif print_to_console == 2:
        print("====================================")
        print(f"{msgLog}")
        print("====================================")
    # If print_to_console is False or any other falsy value, don't print


def fileNamePath(url, socialNetwork=()):
    logging.info(f" ----> Url: {url}")
    logging.info(f"socialNetwork: {socialNetwork}")
    urlParsed = urllib.parse.urlparse(url)
    myNetloc = urlParsed.netloc
    if not myNetloc:
        myNetloc = url
    if ("twitter" in myNetloc) or ("reddit" in myNetloc):
        myNetloc = f"{myNetloc}_{urlParsed.path[1:]}"
    if myNetloc.endswith("/"):
        myNetloc = myNetloc[:-1]
    myNetloc = myNetloc.replace("/", "_")
    if not socialNetwork:
        theName = f"{DATADIR}/{myNetloc}"
    else:
        myFile = f"{DATADIR}/{myNetloc}_" f"{socialNetwork[0]}_{socialNetwork[1]}"
        theName = os.path.expanduser(myFile)
    return theName


def checkFile(fileName, indent=""):
    msgLog = f"{indent} Start checkFile"
    logMsg(msgLog, 2, 0)
    msgLog = f"{indent}  File: {fileName}"
    logMsg(msgLog, 2, 0)
    dirName = os.path.dirname(fileName)

    msgRes = " File OK"
    if not os.path.isdir(dirName):
        msgRes = f"Directory {dirName} does not exist."
    elif not os.path.isfile(fileName):
        msgRes = f"File {fileName} does not exist."

    logMsg(f"{indent}  {msgRes}", 2, 0)
    msgLog = f"{indent} End checkFile"
    logMsg(msgLog, 2, 0)
    return msgRes


def getLastLink(fileName, indent=""):
    msgLog = f"fileName: {fileName}"
    logMsg(msgLog, 2, 0)
    linkLast = ""
    timeLast = 0
    msgLog = checkFile(fileName, indent)
    if "OK" not in msgLog:
        msgLog = f"{indent} {msgLog}"
        logMsg(msgLog, 3, 0)
    else:
        with open(fileName, "rb") as f:
            linkLast = f.read().decode().split()  # Last published
        timeLast = os.path.getmtime(fileName)
    if len(linkLast) == 1:
        return (linkLast[0], timeLast)
    else:
        return (linkLast, timeLast)


def checkLastLink(url, socialNetwork=()):
    # Redundant with moduleCache
    fileNameL = fileNamePath(url, socialNetwork) + ".last"
    msgLog = f"Checking last link: {fileNameL}"
    logMsg(msgLog, 2, 0)
    # print("Checking last link: %s" % fileNameL)
    (linkLast, timeLast) = getLastLink(fileNameL)
    return (linkLast, timeLast)


def newUpdateLastLink(url, link, lastLink, socialNetwork=()):
    if isinstance(lastLink, list):
        link = "\n".join(["{}".format(post[1]) for post in lastLink])
        link = link + "\n" + "\n".join(lastLink)

    fileName = fileNamePath(url, socialNetwork) + ".last"

    msgLog = checkFile(fileName)
    if "OK" in msgLog:
        with open(fileName, "w") as f:
            if isinstance(link, bytes):
                f.write(link.decode())
            elif isinstance(link, str):
                f.write(link)
            else:
                f.write(link[0])


def updateLastLink(url, link, socialNetwork=(), indent=""):
    msgLog = f"{indent} updateLastLink {socialNetwork}"
    logMsg(msgLog, 1, 0)
    msgLog = f"{indent} Url: {url} Link: {link} " f"SocialNetwork: {socialNetwork}"
    logMsg(msgLog, 2, 0)
    fileName = fileNamePath(url, socialNetwork) + ".last"

    msgLog = f"fileName: {fileName}"
    logMsg(msgLog, 2, 0)
    msgLog = checkFile(fileName, indent)
    logMsg(msgLog, 2, 0)
    if "OK" not in msgLog:
        msgLog = f"fileName: {fileName} does not exist, I'll create it"
        logMsg(msgLog, 2, 0)
    with open(fileName, "w") as f:
        if isinstance(link, bytes):
            f.write(link.decode())
        elif isinstance(link, str):
            f.write(link)
        else:
            f.write(link[0])


def getModule(profile, indent=""):
    # https://stackoverflow.com/questions/41678073/import-class-from-module-dynamically
    indent = f"{indent} "
    msgLog = f"{indent} Start getModule {profile}"
    logMsg(msgLog, 2, 0)

    # Convert profile to module/class name
    # Handle camelCase: filtermanager -> FilterManager, gcalendar -> Gcalendar
    serviceName = profile.capitalize()
    # If original has capital letters after first position, preserve them
    if any(c.isupper() for c in profile[1:]):
        # Already camelCase, use as-is with first letter capitalized
        serviceName = profile[0].upper() + profile[1:]

    module_name = f"socialModules.module{serviceName}"
    class_name = f"module{serviceName}"

    api = None  # Initialize api to None

    try:
        mod = importlib.import_module(module_name)
        cls = getattr(mod, class_name)
        api = cls(indent)
        msgLog = f"{indent} End getModule"
        logMsg(msgLog, 2, 0)
        indent = indent[:-1]
    except ImportError:
        logMsg(f"{indent} Module {module_name} not found.", 3, 1)
    except AttributeError:
        logMsg(f"{indent} Class {class_name} not found in module {module_name}.", 3, 1)

    return api


def getApi(profile, nick, indent="", channel=None):
    msgLog = f"{indent} Start getApi with channel {channel}"
    logMsg(msgLog, 2, 0)

    api = getModule(profile, indent)

    result_api = None

    if api is None:
        logMsg(f"{indent} Failed to get API module for profile: " f"{profile}", 3, 1)
    else:
        api.profile = profile
        api.nick = nick
        api.indent = f"{indent} "
        api.setClient(nick)
        if channel:
            api.setPage(channel)
        if len(indent) > 0:
            api.indent = f"{indent[:-1]}"
        else:
            api.indent = ""
        api.setPostsType("posts")
        result_api = api

    msgLog = f"{indent} End getApi"
    logMsg(msgLog, 2, 0)
    return result_api


def nameModule():
    import inspect

    stack = inspect.stack()
    info = stack[1]
    name = info.filename
    pos = name.rfind("module")
    name = name[pos + len("module") : -3]
    return name


def safe_get(data, keys, default=""):
    """Safely retrieves nested values from a dictionary."""
    try:
        if isinstance(keys, str):
            keys = [keys, ]
        for key in keys:
            data = data[key]
        return data
    except (KeyError, TypeError):
        return default


def select_from_list(
    options,
    identifier="",
    selector="",
    negation_selector="",
    default="",
    title="",
    more_options=[],
):
    """selects an option form an iterable element, based on some identifier

    we can make an initial selection of elements that contain 'selector'
    we can select based on numbers or in substrings of the elements
    of the list.
    """
    if not options:
        return -1, ""

    if options and (
        isinstance(options[0], dict)
        or (hasattr(options[0], "__slots__"))
        or hasattr(options[0], "name")
    ):
        if callable(identifier):
            names = [identifier(el) for el in options]
        else:
            names = [
                (
                    safe_get(
                        el,
                        [
                            identifier,
                        ],
                    )
                    if isinstance(el, dict)
                    else getattr(el, identifier)
                )
                for el in options
            ]
    else:
        names = options + more_options if more_options else options
    sel = -1
    names_sel = names.copy()
    if selector:
        names_sel = [opt for opt in names if selector in opt]  # + more_options
    if negation_selector:
        names_sel = [opt for opt in names if negation_selector not in opt]
    if more_options:
        names_sel.extend(more_options)
    names_sel = list(reversed(list(dict.fromkeys(reversed(names_sel)))))
    # Keep last occurrence for duplicates, preserving order
    options_sel = names_sel.copy()
    click.echo(f"\n{title}")
    while options_sel and len(options_sel) > 1:
        text_sel = ""
        if title:
            text_sel = f"Title: {title}"
        for i, elem in enumerate(options_sel):
            text_sel = f"{text_sel}\n{i}) {elem}"
        terminal_size = shutil.get_terminal_size(fallback=(80, 24))
        logging.debug(
            f"Rows: {terminal_size.lines} Columns: {terminal_size.columns}"
        )
        if text_sel.count("\n") > terminal_size.lines - 2:
            click.echo_via_pager(text_sel)
        else:
            click.echo(text_sel)
        msg = "Selection"
        # msg += f"({default}) " if default else ""
        sel = click.prompt(msg, default=default)
        if sel == "" and default:
            sel = names.index(default)
            options_sel = []
        elif not sel.isdigit():
            logging.debug(f"Opt: {sel}")
            options_sel = [opt for opt in options_sel if sel.lower() in str(opt).lower()]
            if not options_sel:
                options_sel = names_sel.copy()
                options_sel = [opt for opt in options_sel if sel[:4].lower() in str(opt).lower()]
            # if len(options_sel) == 1:
            #     if not options_sel[0] in more_options:
            #         sel = names.index(options_sel[0])
            #     options_sel = []
            # elif
            if len(options_sel) == 0:
                options_sel = names_sel.copy()
        else:
            # Now we select the original number
            if int(sel) < len(options_sel):
                selected_option = options_sel[int(sel)]
                if selected_option in names:
                    sel = names.index(selected_option)
                else:
                    sel = selected_option
                options_sel = []
            else:
                options_sel = names_sel.copy()

    if len(options_sel) == 1:
        if ((more_options and options_sel[0] not in more_options)
            or not more_options):
            sel = names.index(options_sel[0])

    logging.debug(f"Sel: {sel}")
    if isinstance(sel, int) and int(sel) < len(names):
        logging.debug(f"- {names[int(sel)]}")
        name = names[int(sel)]
    else:
        logging.debug("- is an extra option")
        name = sel

    return sel, name


def extract_nick_from_url(url):
    result = url
    url_parsed = urllib.parse.urlparse(url)
    # if url and (url.startswith("http")):
    #    result = url.split("//", 1)[1]
    url_netloc = str(url_parsed.netloc)
    if (
        (url_netloc.count(".") > 1)
        and (url_netloc.split(".")[0] in ["www"])
    ) or (url_netloc.count(".") == 1):
        result = f"{url_parsed.netloc}{url_parsed.path}"
    else:
        result = f"{url_parsed.netloc}"
    if url_parsed.query:
        result = f"{result}?{url_parsed.query}"

    return result
