import sys
import time

import imgurpython
from imgurpython import ImgurClient

from socialModules.configMod import *
from socialModules.moduleContent import *

# from socialModules.moduleQueue import *


class moduleImgur(Content):  # , Queue):
    def getKeys(self, config):
        if self.user.find("http") >= 0:
            user = self.user.split("/")[-1]
        else:
            user = self.user
        client_id = config.get(user, "client_id")
        client_secret = config.get(user, "client_secret")
        access_token = config.get(user, "access_token")
        refresh_token = config.get(user, "refresh_token")

        return (client_id, client_secret, access_token, refresh_token)

    def initApi(self, keys):
        self.service = "Imgur"

        self.nick = self.user.split("/")[-1]
        client_id = keys[0]
        client_secret = keys[1]
        access_token = keys[2]
        refresh_token = keys[3]

        try:
            client = ImgurClient(client_id, client_secret, access_token, refresh_token)
        except:
            client = None
            reply = self.report(self.service, "", "", sys.exc_info())
            logging.info(reply)

        return client

    def get_user_info(self, client):
        return f"{self.user}"

    def setApiPosts(self, **kwargs):
        posts = []
        client = self.getClient()
        # msgLog = (f"{self.indent} Client: {client} {self.user} ")
        # logMsg(msgLog, 2, 0)
        if self.user.find("https") >= 0:
            # FIXME. This should be a method
            user = self.user.split("/")[-1]
        else:
            user = self.user

        # msgLog = (f"{self.indent} User: {user}")
        # logMsg(msgLog, 2, 0)

        if client:
            albums = None
            try:
                albums = client.get_account_albums(user)
            except:
                msgLog = f"{self.indent} Failed connection"
                logMsg(msgLog, 1, False)

            if albums:
                for album in albums:
                    # msgLog = (f"{self.indent} Title: "
                    #           f"{time.ctime(album.datetime)} "
                    #           f"{album.title}")
                    # logMsg(msgLog, 2, 0)
                    if album.in_gallery:
                        posts.append(album)
        else:
            msgLog = f"{self.indent} setApiPosts No client configured!"
            logMsg(msgLog, 3, False)
        return posts

    def setApiDrafts(self, **kwargs):
        posts = []
        client = self.getClient()
        # msgLog = (f"{self.indent} Client: {client}")
        # logMsg(msgLog, 2, 0)
        # msgLog = (f"{self.indent} User: {self.user}")
        # logMsg(msgLog, 2, 0)

        if client:
            if self.user.find("http") >= 0:
                user = self.user.split("/")[-1]
            else:
                user = self.user

            # msgLog = (f"{self.indent} User: {user}")
            # logMsg(msgLog, 2, 0)
            try:
                albums = client.get_account_albums(user)
            except:
                msgLog = f"{self.indent} Error getting albums"
                logMsg(msgLog, 3, False)
                albums = []

            for album in albums:
                # info = f"{time.ctime(album.datetime)} {album.title}"
                # msgLog = (f"{self.indent} Info: {info}")
                # logMsg(msgLog, 2, 0)
                if not album.in_gallery:
                    info = f"{time.ctime(album.datetime)} {album.title}"
                    msgLog = f"{self.indent} Info: {info}"
                    posts.append(album)
                    # logging.info(f"Draft: {info}")
        else:
            msgLog = f"{self.indent} setApiDrafts No client configured!"
            logMsg(msgLog, 3, False)

        return posts

    def editApiTitle(self, post, newTitle):
        idPost = self.getPostId(post)
        fields = {"ids": None, "title": newTitle}
        # 'ids' parameter is optional but in the Python package check for it
        return self.getClient().update_album(idPost, fields)

    def getPost(self, i):
        self.indent = f"{self.indent} "
        msgLog = f"{self.indent} Start getPost pos {i}."
        logMsg(msgLog, 2, False)
        post = None
        posts = self.getPosts()
        if posts and (i >= 0) and (i < len(posts)):
            post = posts[i]
        elif posts and i < -1:
            # When pos is -1 the post is is position 0, the last one.
            # When pos is < -1 there can be drafts and we just want
            # to post the first one
            pos = len(posts)
            post = posts[pos - 1]

        msgLog = f"{self.indent} End getPost"
        logMsg(msgLog, 2, False)
        self.indent = self.indent[:-1]
        return post

    def setPostTitle(self, post, newTitle):
        post.title = newTitle

    def getApiPostTitle(self, post):
        title = ""
        try:
            title = post.title
        except:
            title = ""
        return title

    def getPostContentHtml(self, post):
        content = ""
        if post.description:
            content = post.description
        return content

    def getPostContentLink(self, post):
        return post.link

    def editApiLink(self, post, newLink):
        post.link = newLink

    def setPostLink(self, post, newLink):
        post.link = newLink

    def getApiPostLink(self, post):
        link = ""
        if self.getPostsType() == "cache":
            return post[1]
        else:
            try:
                link = post.link
            except:
                link = ""
        return link

    def getPostImage(self, post):
        # FIXME. Need rethinking
        return self.getPostId(post)

    def getPostId(self, post):
        idPost = ""
        if post:
            idPost = post.id
        return idPost

    def processReply(self, reply):
        res = ""
        msgLog = f"{self.indent}Reply: {reply}"
        logMsg(msgLog, 2, False)

        if isinstance(reply, dict) and "link" in reply:
            # Success: The reply is a dictionary with the image link.
            res = reply["link"]
        elif isinstance(reply, str) and "Fail!" in reply:
            # Failure: The reply is an explicit failure string.
            res = reply
            if "Image already in gallery." in res:
                res += " SAVELINK"
        elif isinstance(reply, str) and "OK" in reply:
            res = reply
        elif not reply:
            # Failure: The reply is None, False, or empty.
            res = "Fail! No reply from API."
        else:
            # Failure: The reply is in an unexpected format.
            res = reply

        return res

    def publishNextPost(self, apiSrc):
        # We just store the post, we need more information than the title,
        # link and so on.
        reply = ""
        msgLog = (
            f"{self.indent} Publishing next post from {apiSrc} in " f"{self.service}"
        )
        logMsg(msgLog, 1, False)
        try:
            post = apiSrc.getNextPost()
            if post:
                res = self.publishApiPost(api=apiSrc, post=post)
                reply = self.processReply(res)
            else:
                reply = "No posts available"
        except:
            reply = self.report(self.service, apiSrc, sys.exc_info())

        return reply

    def publishApiPost(self, *args, **kwargs):
        idPost = None

        if kwargs:
            more = kwargs
            post = more.get("post", "")
            api = more.get("api", "")
            title = api.getPostTitle(post)
            idPost = api.getPostId(post)

        if not idPost:
            self.res_dict["error_message"] = "No post ID provided to publish."
            return self.res_dict

        msgLog = f"{self.indent} Publishing in: {self.service}"
        logMsg(msgLog, 1, False)
        msgLog = f"{self.indent}  Post ID: {idPost}"
        logMsg(msgLog, 1, False)
        api = self.getClient()

        try:
            res_api = api.share_on_imgur(idPost, title, terms=0)
            self.res_dict["raw_response"] = res_api
            if res_api:
                self.res_dict["success"] = True
                self.res_dict["post_url"] = f"https://imgur.com/gallery/{idPost}"
            else:
                self.res_dict["error_message"] = (
                    "Imgur API returned a non-successful status."
                )

        except imgurpython.helpers.error.ImgurClientError as e:
            if "Image already in gallery." in str(e):
                self.res_dict["error_message"] = "Image already in gallery."
                # This could be considered a "soft" failure, you might want to
                # handle it differently
                # FIXME Postaction: delete?
                self.res_dict["success"] = False
            else:
                self.res_dict["error_message"] = self.report(
                    self.getService(),
                    kwargs,
                    "Unexpected ImgurClientError",
                    sys.exc_info(),
                )
            self.res_dict["raw_response"] = e
        except Exception as e:
            self.res_dict["error_message"] = self.report(
                "Imgur", post, idPost, sys.exc_info()
            )
            self.res_dict["raw_response"] = e

        return self.res_dict

    def delete(self, j):
        msgLog = f"{self.indent} Deleting {j}"
        logMsg(msgLog, 1, False)
        post = self.obtainPostData(j)
        msgLog = f"{self.indent} Deleting {post[0]}"
        logMsg(msgLog, 1, False)
        post = self.obtainPostData(j)
        idPost = self.posts[j].id
        msgLog = f"{self.indent} id {idPost}"
        logMsg(msgLog, 2, False)
        post = self.obtainPostData(j)
        msgLog = f"{self.indent} {self.getClient().album_delete(idPost)}"
        logMsg(msgLog, 2, False)
        # FIXME is this ok?
        sys.exit()
        self.posts = self.posts[:j] + self.posts[j + 1 :]
        self.updatePostsCache()

        msgLog = f"{self.indent} Deleted {post[0]}"
        logMsg(msgLog, 2, False)
        return f"{post[0]}"

    def extractImages(self, post):
        res = []
        client = self.getClient()
        album_id = self.getPostId(post)
        data = None
        if not client:
            msgLog = f"{self.indent} Imgur client is not initialized."
            logMsg(msgLog, 1, False)
        elif not album_id:
            msgLog = f"{self.indent} Missing album id for post: {post}"
            logMsg(msgLog, 1, False)
        else:
            try:
                data = client.get_album_images(album_id)
            except imgurpython.helpers.error.ImgurClientError as e:
                msgLog = f"{self.indent} Imgur API error for album {album_id}: {e}"
                logMsg(msgLog, 1, False)
                self.report(self.getService(), post, album_id, sys.exc_info())
            except Exception as e:
                msgLog = (
                    f"{self.indent} Unexpected error fetching album {album_id}: {e}"
                )
                logMsg(msgLog, 1, False)
                self.report(self.getService(), post, album_id, sys.exc_info())

        if data:
            title = self.getPostTitle(post)
            for img in data:
                # msgLog = (f"{self.indent} Img: {img}")
                # logMsg(msgLog, 2, 0)
                if img.type == "video/mp4":
                    # msgLog = (f"{self.indent} Es vídeo")
                    # logMsg(msgLog, 2, 0)
                    urlImg = img.mp4
                else:
                    # msgLog = (f"{self.indent} Es imagen")
                    # logMsg(msgLog, 2, 0)
                    urlImg = img.link
                # import inspect
                # loggin.debug(inspect.getmembers(img)[2][1])
                # urlImg = 'https://i.imgur.com/{}.jpg'.format(img.id)
                titleImg = img.description
                if titleImg:
                    parts = titleImg.split("#")
                    description = parts[0]
                    tags = [tag.strip() for tag in parts[1:] if tag.strip()]
                else:
                    description = ""
                    tags = []
                myDate = ""
                if img.name:
                    try:
                        from dateutil.parser import parse

                        myDate = str(parse(img.name.split("_")[1])).split(" ")[0]
                        tags.append(myDate)
                    except (IndexError, ValueError, TypeError):
                        msgLog = f"{self.indent} Name in different format {img.name}"
                        logMsg(msgLog, 3, False)

                res.append((urlImg, title, description.strip(), tags, myDate))
        return res

    def getNumPostsData(self, num, i, lastLink):
        listPosts = []
        posts = self.getPosts()
        msgLog = f"{self.indent} Eo posts: {posts}"
        logMsg(msgLog, 2, False)
        msgLog = f"{self.indent} Eo posts last: {lastLink}"
        logMsg(msgLog, 2, False)
        num = 1
        # Only one post each time
        j = 0
        msgLog = f"{self.indent} i: {i}, len: {len(posts)}"
        logMsg(msgLog, 2, False)
        for ii in range(min(i, len(posts)), 0, -1):
            # logging.info(f"iii: {ii}")
            ii = ii - 1
            if ii < 0:
                break
            idPost = self.getPostId(posts[ii])
            # logging.info(f"idPost: {idPost}")
            if not (
                (idPost in lastLink) or ("https://imgur.com/a/" + idPost in lastLink)
            ):
                # Only posts that have not been posted previously. We
                # check by link (post[1]) We don't use this code here.
                post = self.obtainPostData(ii)
                listPosts.append(post)

                j = j + 1
                if j == num:
                    break

        return listPosts


def main():
    import logging

    logging.basicConfig(
        stream=sys.stdout, level=logging.DEBUG, format="%(asctime)s %(message)s"
    )

    from socialModules.moduleTester import ModuleTester

    imgur_module = moduleImgur()
    tester = ModuleTester(imgur_module)
    tester.run()


if __name__ == "__main__":
    main()
