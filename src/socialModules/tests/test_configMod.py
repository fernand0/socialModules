from unittest.mock import patch


from socialModules.configMod import getApi, getModule, select_from_list


def test_getModule_success():
    # Assuming 'Rss' is a valid module that can be loaded
    module = getModule("Rss")
    assert module is not None


def test_getModule_importerror():
    module = getModule("NonExistentModule")
    assert module is None


@patch("socialModules.configMod.getModule", return_value=None)
def test_getApi_fail(mock_get_module):
    api = getApi("NonExistentModule", "test_nick")
    assert api is None


@patch("socialModules.configMod.shutil.get_terminal_size")
@patch("socialModules.configMod.click.prompt", return_value="0")
def test_select_from_list_without_terminal_output(mock_prompt, mock_terminal_size):
    mock_terminal_size.return_value.lines = 24
    mock_terminal_size.return_value.columns = 80

    selected, value = select_from_list(["first", "second"])

    assert selected == 0
    assert value == "first"


@patch("socialModules.configMod.shutil.get_terminal_size")
@patch("socialModules.configMod.click.prompt", return_value="1")
def test_select_from_list_numeric_more_option_with_identifier(
    mock_prompt, mock_terminal_size
):
    mock_terminal_size.return_value.lines = 24
    mock_terminal_size.return_value.columns = 80

    options = [{"name": "first"}]
    selected, value = select_from_list(
        options, identifier="name", more_options=["-None"]
    )

    assert selected == "-None"
    assert value == "-None"


@patch("socialModules.configMod.shutil.get_terminal_size")
@patch("socialModules.configMod.click.prompt", return_value="0")
def test_select_from_list_with_callable_identifier(mock_prompt, mock_terminal_size):
    mock_terminal_size.return_value.lines = 24
    mock_terminal_size.return_value.columns = 80

    options = [{"subject": "first"}]
    selected, value = select_from_list(
        options,
        identifier=lambda post: post["subject"],
    )

    assert selected == 0
    assert value == "first"


# To test AttributeError, we would need to create a dummy module
# without the expected class, which is more involved.
# For now, we'll stick to testing ImportError.
