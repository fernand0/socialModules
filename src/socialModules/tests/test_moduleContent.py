from socialModules.moduleContent import Content, display_posts


class TestDisplayPosts:
    def test_displays_titles_by_default(self, capsys):
        class Api:
            def getPosts(self):
                return ["first", "second"]

            def getPostTitle(self, post):
                return post.title()

        displayed = display_posts(Api())

        assert displayed == ["first", "second"]
        assert capsys.readouterr().out == "0) First\n1) Second\n"

    def test_uses_the_requested_limit_formatter_and_separator(self, capsys):
        class Api:
            def getPosts(self):
                return []

        displayed = display_posts(
            Api(),
            ["first", "second", "third"],
            format_post=lambda post: f"Post: {post}",
            limit=2,
            separator=": ",
            title="Recent posts:",
        )

        assert displayed == ["second", "third"]
        assert capsys.readouterr().out == "Recent posts:\n0: Post: second\n1: Post: third\n"


class _DummyMediaContent(Content):
    def __init__(self, posts, images_by_id):
        super().__init__()
        self.posts = posts
        self._images_by_id = images_by_id
        self.extract_calls = 0

    def getPostLink(self, post):
        return post.get("link", "")

    def extractImages(self, post):
        self.extract_calls += 1
        return self._images_by_id.get(post["id"])


class TestImagesCode:
    def test_image_with_description_and_trailing_nbsp(self):
        post = {"id": "1", "link": "https://imgur.com/a/1"}
        images = [
            (
                "https://i.imgur.com/pic.jpg",
                "Don't stop \xa0",
                "A <great> photo & caption",
                [],
            )
        ]
        api = _DummyMediaContent([post], {"1": images})

        expected = (
            "<p>A &lt;great&gt; photo &amp; caption</p>\n"
            '<figure><a href="https://imgur.com/a/1">'
            '<img src="https://i.imgur.com/pic.jpg" '
            'alt="Don&#x27;t stop" '
            'style="width:auto;max-width:100%;height:auto;">'
            "</a></figure>"
        )
        assert api.getImagesCode(0) == expected
        assert api.getPostImagesCode(post) == expected

    def test_single_intro_with_multiple_dated_images(self):
        post = {"id": "1b", "link": "https://imgur.com/a/D3li0nP"}
        images = [
            (
                "https://i.imgur.com/zKBTUtR.jpeg",
                "Las nuevas hojas.",
                "Nos la regalaron antes del verano.\n",
                ["2026-12-11"],
                "2026-12-11",
            ),
            (
                "https://i.imgur.com/older.jpeg",
                "Las nuevas hojas.",
                "",
                ["2026-11-07"],
                "2026-11-07",
            ),
        ]
        api = _DummyMediaContent([post], {"1b": images})

        expected = (
            "<p>Nos la regalaron antes del verano.</p>\n"
            '<h4><time datetime="2026-12-11">2026-12-11</time></h4>\n'
            '<figure><a href="https://imgur.com/a/D3li0nP">'
            '<img src="https://i.imgur.com/zKBTUtR.jpeg" '
            'alt="Las nuevas hojas. 2026-12-11" '
            'style="width:auto;max-width:100%;height:auto;">'
            "</a></figure>\n"
            '<h4><time datetime="2026-11-07">2026-11-07</time></h4>\n'
            '<figure><a href="https://imgur.com/a/D3li0nP">'
            '<img src="https://i.imgur.com/older.jpeg" '
            'alt="Las nuevas hojas. 2026-11-07" '
            'style="width:auto;max-width:100%;height:auto;">'
            "</a></figure>"
        )
        assert api.getImagesCode(0) == expected

    def test_single_intro_is_hoisted_even_if_on_later_image(self):
        post = {"id": "1c", "link": "https://imgur.com/a/1c"}
        images = [
            ("https://i.imgur.com/1.jpeg", "Album", "", [], "2026-11-07"),
            ("https://i.imgur.com/2.jpeg", "Album", "Intro text", [], "2026-12-11"),
        ]
        api = _DummyMediaContent([post], {"1c": images})

        html_out = api.getImagesCode(0)
        assert html_out.startswith("<p>Intro text</p>\n<h4>")
        assert html_out.count("<p>Intro text</p>") == 1

    def test_image_without_description_or_title(self):
        post = {"id": "2", "link": "https://imgur.com/a/2"}
        images = [("https://i.imgur.com/pic.png", None, "", [])]
        api = _DummyMediaContent([post], {"2": images})

        expected = (
            '<figure><a href="https://imgur.com/a/2">'
            '<img src="https://i.imgur.com/pic.png" alt="" '
            'style="width:auto;max-width:100%;height:auto;">'
            "</a></figure>"
        )
        assert api.getImagesCode(0) == expected

    def test_image_without_post_link_omits_anchor(self):
        post = {"id": "3"}
        images = [("https://i.imgur.com/pic.png", "Title", "", [])]
        api = _DummyMediaContent([post], {"3": images})

        assert (
            api.getImagesCode(0)
            == '<figure><img src="https://i.imgur.com/pic.png" alt="Title" '
            'style="width:auto;max-width:100%;height:auto;"></figure>'
        )

    def test_video_uses_source_tag_and_matches_query_string_and_case(self):
        post = {"id": "4", "link": "https://imgur.com/a/4"}
        images = [
            ("https://i.imgur.com/clip.MP4?token=abc", "Clip", "Desc", []),
            ("https://i.imgur.com/clip2.mp4", None, None, []),
        ]
        api = _DummyMediaContent([post], {"4": images})

        expected = (
            "<p>Desc</p>\n"
            '<figure><video width="640" height="360" controls>'
            '<source src="https://i.imgur.com/clip.MP4?token=abc" type="video/mp4">'
            "</video></figure>\n"
            '<figure><video width="640" height="360" controls>'
            '<source src="https://i.imgur.com/clip2.mp4" type="video/mp4">'
            "</video></figure>"
        )
        assert api.getImagesCode(0) == expected

    def test_invalid_index_and_none_images_return_empty_string(self):
        post = {"id": "5", "link": "https://imgur.com/a/5"}
        api = _DummyMediaContent([post], {"5": None})

        assert api.getImagesCode(-1) == ""
        assert api.getImagesCode(1) == ""
        assert api.getImagesCode(0) == ""

    def test_whitespace_only_title_and_non_tuple_items(self):
        post = {"id": "6", "link": "https://imgur.com/a/6"}
        images = [
            "https://example.com/bare-string.jpg",
            (None, "Title", "Desc", []),
            ("https://i.imgur.com/ok.jpg", " \xa0", "Only desc", []),
        ]
        api = _DummyMediaContent([post], {"6": images})

        expected = (
            "<p>Only desc</p>\n"
            '<figure><a href="https://imgur.com/a/6">'
            '<img src="https://i.imgur.com/ok.jpg" alt="" '
            'style="width:auto;max-width:100%;height:auto;">'
            "</a></figure>"
        )
        assert api.getImagesCode(0) == expected

    def test_get_post_images_data_extracts_once_and_deduplicates_tags(self):
        post = {"id": "7", "link": "https://imgur.com/a/7"}
        images = [
            ("https://i.imgur.com/1.jpg", "Album", "First", ["cat", "art"]),
            ("https://i.imgur.com/2.jpg", "Album", "Second", ["art", "2026-01-01"]),
            "https://example.com/bare-string.jpg",
        ]
        api = _DummyMediaContent([post], {"7": images})

        code, tags = api.getPostImagesData(post)

        assert api.extract_calls == 1
        assert tags == ["cat", "art", "2026-01-01"]
        assert "<p>First</p>" in code
        assert "<p>Second</p>" in code

    def test_get_images_tags_handles_invalid_index_and_none(self):
        post = {"id": "8", "link": "https://imgur.com/a/8"}
        api = _DummyMediaContent([post], {"8": None})

        assert api.getImagesTags(-1) == []
        assert api.getImagesTags(1) == []
        assert api.getImagesTags(0) == []

    def test_wordpress_publish_api_post_calls_extract_images_once(self, monkeypatch):
        from socialModules import moduleWordpress as wp_module

        post = {"id": "9", "title": "My Album", "link": "https://imgur.com/a/9"}
        images = [
            ("https://i.imgur.com/1.jpg", "My Album", "Caption", ["tag1", "tag2"]),
        ]
        api = _DummyMediaContent([post], {"9": images})
        api.getPostTitle = lambda p: p["title"]

        wp = wp_module.moduleWordpress()
        wp.api_base2 = "https://example.com/wp-json/"
        wp.api_posts = "{}"
        wp.my_site = "posts"
        wp.headers = {}
        wp.checkTags = lambda tags: [10, 20]

        captured = {}

        class DummyResponse:
            status_code = 201

            def raise_for_status(self):
                return None

            def json(self):
                return {"link": "https://example.com/my-album"}

        def fake_post(url, headers=None, data=None):
            captured["data"] = data
            return DummyResponse()

        monkeypatch.setattr(wp_module.requests, "post", fake_post)

        res = wp.publishApiPost(api=api, post=post)

        assert res["success"] is True
        assert api.extract_calls == 1
        assert captured["data"]["title"] == "My Album"
        assert captured["data"]["tags"] == "10,20"
        assert "<p>Caption</p>" in captured["data"]["content"]

    def test_wordpress_publish_api_post_aborts_on_empty_media_content(
        self, monkeypatch
    ):
        from socialModules import moduleWordpress as wp_module

        post = {"id": "10", "title": "Broken Album", "link": "https://imgur.com/a/10"}
        api = _DummyMediaContent([post], {"10": []})
        api.getPostTitle = lambda p: p["title"]

        wp = wp_module.moduleWordpress()
        called = False

        def fake_post(url, headers=None, data=None):
            nonlocal called
            called = True
            return None

        monkeypatch.setattr(wp_module.requests, "post", fake_post)

        res = wp.publishApiPost(api=api, post=post)

        assert res["success"] is False
        assert "Content is required" in res["error_message"]
        assert not called

    def test_imgur_extract_images_returns_date_separately(self):
        from types import SimpleNamespace

        from socialModules.moduleImgur import moduleImgur

        img1 = SimpleNamespace(
            type="image/jpeg",
            link="https://i.imgur.com/zKBTUtR.jpeg",
            mp4="",
            description="Nos la regalaron antes del verano.\n#plantas ##casa #",
            name="IMG_20261211_120000",
        )
        img2 = SimpleNamespace(
            type="image/jpeg",
            link="https://i.imgur.com/older.jpeg",
            mp4="",
            description="",
            name="IMG_20261107_093000",
        )

        imgur = moduleImgur()
        imgur.getPostTitle = lambda post: "Las nuevas hojas."
        imgur.getPostId = lambda post: "D3li0nP"
        imgur.getClient = lambda: SimpleNamespace(
            get_album_images=lambda _: [img1, img2]
        )

        res = imgur.extractImages({})

        assert res[0] == (
            "https://i.imgur.com/zKBTUtR.jpeg",
            "Las nuevas hojas.",
            "Nos la regalaron antes del verano.",
            ["plantas", "casa", "2026-12-11"],
            "2026-12-11",
        )
        assert res[1] == (
            "https://i.imgur.com/older.jpeg",
            "Las nuevas hojas.",
            "",
            ["2026-11-07"],
            "2026-11-07",
        )

    def test_imgur_extract_images_handles_errors_and_missing_client(self):
        from types import SimpleNamespace

        import imgurpython

        from socialModules.moduleImgur import moduleImgur

        reported = []

        def make_imgur(client, album_id="D3li0nP"):
            imgur = moduleImgur()
            imgur.getPostTitle = lambda post: "Title"
            imgur.getPostId = lambda post: album_id
            imgur.getClient = lambda: client
            imgur.report = lambda *args: reported.append(args)
            return imgur

        assert make_imgur(None).extractImages({}) == []
        assert make_imgur(SimpleNamespace(), album_id="").extractImages({}) == []
        assert reported == []

        def raise_imgur_error(_):
            raise imgurpython.helpers.error.ImgurClientError("rate limited", 429)

        def raise_runtime_error(_):
            raise RuntimeError("network down")

        err_client = SimpleNamespace(get_album_images=raise_imgur_error)
        assert make_imgur(err_client).extractImages({}) == []
        net_client = SimpleNamespace(get_album_images=raise_runtime_error)
        assert make_imgur(net_client).extractImages({}) == []
        assert len(reported) == 2

        none_client = SimpleNamespace(get_album_images=lambda _: None)
        assert make_imgur(none_client).extractImages({}) == []
