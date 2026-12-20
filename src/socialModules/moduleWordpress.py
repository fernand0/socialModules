import configparser
import json
import logging
import shutil
import sys
import urllib
import urllib.parse

import requests
from bs4 import BeautifulSoup

from socialModules.configMod import CONFIGDIR, logMsg
from socialModules.moduleContent import Content


class moduleWordpress(Content):  # ,Queue):
    def get_user_info(self, client):
        return f"{self.user}"

    def get_post_id_from_result(self, result):
        return result.id

    def getKeys(self, config):
        access_token = config[self.user]["access_token"]
        return (access_token,)

    def initApi(self, keys):
        # self.user = None
        self.wp = None
        self.service = "Wordpress"
        self.tags = None
        self.oauth_base = "https://public-api.wordpress.com/oauth2/authorize?"
        # self.api_auth='authorize'
        # self.api_token='token'
        self.api_auth = "client_id={}&redirect_uri={}&response_type=token&blog={}"
        self.api_base = "https://public-api.wordpress.com/rest/v1/"
        self.api_base2 = "https://public-api.wordpress.com/wp/v2/"
        self.api_user = "me"
        self.api_posts = "sites/{}/posts"
        self.api_tags = "sites/{}/tags"
        self.api_posts_search = "?search={}"
        self.my_site = None
        self.headers = None
        self.access_token = None

        self.access_token = keys[0]

        self.headers = {"Authorization": "Bearer " + self.access_token}
        self.my_site = "{}.wordpress.com".format(self.user)

        return "client"

    def setNick(self, nick=None):
        if not nick:
            nick = self.getUrl()
            nick = nick.split("/")[2].split(".")[0]
        self.nick = nick

    # def setClient(self, user):
    #    logging.info(f"     Connecting Wordpress {user}")
    #    if isinstance(user, str):
    #        self.user = user
    #    elif isinstance(user[1], str):
    #        self.user = user[1]
    #    else:
    #        self.user = user[1][1]

    #    try:
    #        config = configparser.RawConfigParser()
    #        config.read(CONFIGDIR + '/.rssWordpress')

    #        try:
    #            self.access_token =  config.get(self.user, "access_token")
    #            logging.info(f"     Connected {user}")
    #        except:
    #            logging.info(f"     Not Connected {user}")
    #            logging.warning("Access key does not exist!")
    #            logging.warning("Unexpected error:", sys.exc_info()[0])
    #    except:
    #            logging.info(f"     Not Not Connected {user}")
    #            logging.warning("Config file does not exists")
    #            logging.warning("Unexpected error:", sys.exc_info()[0])

    #    self.headers = {'Authorization':'Bearer '+self.access_token}
    #    self.my_site="{}.wordpress.com".format(self.user)

    def authorize(self):
        url = f"https://{self.user}.wordpress.com/"
        name = self.user
        # Second the authentication data of the blog
        config = configparser.RawConfigParser(interpolation=None)
        configWordpress = CONFIGDIR + "/.rssWordpress"
        config.read(configWordpress)
        try:
            redirect_uri = config.get(name, "redirect_uri")
            client_id = config.get(name, "Client_ID")
            param = self.api_auth.format(
                client_id, urllib.parse.quote(redirect_uri), url
            )
            print(
                f"Paste this URL in your browser and allow the application: "
                f"{self.oauth_base}{param}"
            )

            resUrl = input("Paste the resulting URL: ")
            splitUrl = urllib.parse.urlsplit(resUrl)
            print(f"split: {splitUrl}")
            print(f"split: {splitUrl.fragment}")
            result = urllib.parse.parse_qsl(splitUrl.fragment)
            print(f"result: {result}")
            token = urllib.parse.unquote(result[0][1])  # Wrong?
            token = result[0][1]
            print(f"token: {token}")
            print(f"name: {name}")
            config.set(name, "access_token", token)
            # Make a backup
            shutil.copyfile(configWordpress, "{}.bak".format(configWordpress))
            with open(configWordpress, "w") as configfile:
                config.write(configfile)
        except Exception as e:
            logging.warning(f"Authorization failed: {e}")

    def setApiPosts(self, **kwargs):
        morePosts = kwargs.get("morePosts")
        posts = []
        numPosts = 100
        try:
            result = requests.get(
                self.api_base
                + self.api_posts.format(self.my_site)
                + f"?number={numPosts}",
                headers=self.headers,
            ).json()
            if "posts" in result:
                posts = result["posts"]
            if morePosts:
                posts2 = requests.get(
                    self.api_base
                    + self.api_posts.format(self.my_site)
                    + "?number=100&page=2",
                    headers=self.headers,
                ).json()["posts"]
                posts.append(posts2)
        except KeyError:
            logging.warning("KeyError probably API Key expired")
            logging.warning("Unexpected error:", sys.exc_info()[0])
            posts = self.report(f"{self.service} API expired", "", "", sys.exc_info())
        except Exception as e:
            posts = self.report(f"{self.service} API", "", "", f"{e}")
        return posts

    # def setPosts(self, morePosts=None):
    #    logging.info("  Setting posts")
    #    self.posts = []
    #    try:
    #        #print(self.api_base + self.api_posts.format(self.my_site))
    #        posts = requests.get(self.api_base +
    #                self.api_posts.format(self.my_site)+'?number=100',
    #                headers = self.headers).json()['posts']
    #        self.posts = posts
    #        if morePosts:
    #            posts2 = requests.get(self.api_base +
    #                self.api_posts.format(self.my_site)+'?number=100&page=2',
    #                headers = self.headers).json()['posts']
    #            self.post.append(posts2)
    #    except KeyError:
    #        logging.warning("KeyError probably API Key expired")
    #        logging.warning("Unexpected error:", sys.exc_info()[0])
    #        return(self.report('Wordpress API expired', '' , '', sys.exc_info()))
    #    except:
    #        return(self.report('Wordpress API', '' , '', sys.exc_info()))
    #    return('OK')

    def setTags(self):
        res = requests.get(
            self.api_base + self.api_tags.format(self.my_site) + "?number=1000"
        )
        if res.ok:
            self.tags = json.loads(res.text)

    def getTags(self):
        return self.tags

    def checkTags(self, tags):
        if isinstance(tags, dict):
            tags = tags["tags"]
        idTags = []
        newTags = []
        if not self.tags:
            self.setTags()

        for tag in tags:
            payload = {"name": tag}
            # I'm trying to create, if not possible, they exist
            res = requests.post(
                self.api_base + self.api_tags.format(self.my_site) + "/new",
                headers=self.headers,
                data=payload,
            )
            reply = json.loads(res.text)

            if "ID" in reply:
                newTags.append(tag)
                idTags.append(reply["ID"])
            else:
                for ttag in self.tags["tags"]:
                    if ttag["name"] == tag:
                        idTags.append(ttag["ID"])
            if newTags:
                # Update list of tags
                self.setTags()

        return idTags

    def processReply(self, reply):
        res = reply
        logging.info("Res: %s" % res)
        if hasattr(res, 'ok') and res.ok:
            resJ = json.loads(res.text)
            logging.debug("Res text: %s" % resJ)
            logging.debug("Res slug: %s" % resJ["generated_slug"])
            title = resJ["title"]["raw"]
            res = "{} - \n https://{}/{}".format(
                title, self.my_site, resJ["generated_slug"]
            )
        elif 'success' in res and res['success']:
            res = reply
        else:
            res = self.report(
                self.service, self, "", f"Res: {res} Fail! Failed authentication."
            )
        return res

    def publishNextPost(self, apiSrc):
        # We just store the post, we need more information than the title,
        # link and so on.
        reply = ""
        logging.info(f"    Publishing next post from {apiSrc} in " f"{self.service}")
        try:
            post = apiSrc.getNextPost()
            if post:
                res = self.publishApiPost(api=apiSrc, post=post)
                reply = self.processReply(res)
            else:
                reply = "Fail! No posts available"
        except Exception as e:
            reply = self.report(self.service, apiSrc, "", f"{e}")

        return reply

    def publishApiPost(self, *args, **kwargs):
        self.res_dict = self.get_empty_res_dict()
        tags = []

        if args and len(args) >= 3:
            title, link, comment = args[:3]
        elif kwargs:
            more = kwargs
            post = more.get("post", "")
            api = more.get("api", "")
            title = api.getPostTitle(post)
            link = api.getPostLink(post)
            if hasattr(api, "getPostImagesData"):
                comment, tags = api.getPostImagesData(post)
            else:
                pos = api.getLinkPosition(link)
                comment = (
                    api.getImagesCode(pos) if hasattr(api, "getImagesCode") else ""
                )
                tags = api.getImagesTags(pos) if hasattr(api, "getImagesTags") else []

        if not title:
            self.res_dict["error_message"] = (
                "Title is required to publish to WordPress."
            )
            return self.res_dict

        if kwargs and not args and not comment:
            self.res_dict["error_message"] = (
                "Content is required to publish to WordPress."
            )
            return self.res_dict

        idTags = self.checkTags(tags) if tags else ""
        if isinstance(idTags, list):
            idTags = ",".join(str(v) for v in idTags)

        payload = {
            "title": title,
            "content": comment,
            "status": "publish",
            "tags": idTags,
        }

        logMsg(f"Payload: {payload}", 1, 0)
        # if link:
        #     payload["meta"] = {"original_link": link}

        try:
            res = requests.post(
                self.api_base2 + self.api_posts.format(self.my_site),
                headers=self.headers,
                data=payload,
            )
            self.res_dict["raw_response"] = res
            res.raise_for_status()  # Will raise an exception for 4xx/5xx errors

            res_json = res.json()
            self.res_dict["raw_response"] = res_json

            if res.status_code in [200, 201] and res_json.get("link"):
                self.res_dict["success"] = True
                self.res_dict["post_url"] = res_json.get("link")
            else:
                self.res_dict["error_message"] = (
                    f"WordPress API error: {res_json.get('message', 'Unknown error')}"
                )

        except requests.exceptions.RequestException as e:
            self.res_dict["error_message"] = f"Network error: {e}"
            if e.response:
                self.res_dict["raw_response"] = e.response.text
        except Exception as e:
            self.res_dict["error_message"] = f"An unexpected error occurred: {e}"

        return self.res_dict

    # def publishPostt(self, post, link='', comment='', tags=[]):
    #     logging.debug("     Publishing in Wordpress...")
    #     title = post
    #     res = None
    #     try:
    #         logging.info("     Publishing: %s %s" % (post,str(tags)))
    #         print("     Publishing: %s %s" % (post,str(tags)))
    #         # The tags must be checked/added previously
    #         idTags = self.checkTags(tags)
    #         logging.info("     Publishing: %s %s" % (post,str(idTags)))
    #         print("     Publishing: %s %s" % (post,str(idTags)))
    #         # They must be in a comma separated string
    #         idTags = ','.join(str(v) for v in idTags)
    #         print("co",comment)
    #         payload = {"title":title,"content":comment,
    #                 "status":'publish',
    #                 # One of: publish, future, draft, pending, private
    #                 'tags':idTags}
    #         res = requests.post(self.api_base2
    #                 + self.api_posts.format(self.my_site),
    #                 headers = self.headers,
    #                 data = payload)
    #         print(res)
    #         if res.ok:
    #             logging.info("Res: %s" % res)
    #             resJ = json.loads(res.text)
    #             logging.debug("Res text: %s" % resJ)
    #             logging.info("Res slug: %s" % resJ['generated_slug'])
    #             return("{} - \n https://{}/{}".format(title,
    #                 self.my_site,
    #                 resJ['generated_slug']))
    #         else:
    #             tres = type(res)
    #             logging.info(f"Res: {res} type {tres}")
    #             print(f"Res: {res} type {tres}")
    #             return("Fail!")
    #     except KeyError:
    #         logging.info("Fail!")
    #         logging.info(self.report('KeyError Wordpress', post,
    #                        link, sys.exc_info()))
    #         return(self.report('Wordpress', post, link, sys.exc_info()))
    #     except:
    #         logging.info("Fail!")
    #         logging.info(self.report('Wordpress', post, link, sys.exc_info()))
    #         return(self.report('Wordpress', post, link, sys.exc_info()))

    #     return 'OK'

    def getApiPostTitle(self, post):
        if "title" in post:
            return post["title"]
        else:
            return ""

    def getApiPostLink(self, post):
        if "URL" in post:
            return post["URL"]
        else:
            return ""

    def extractImages(self, post):
        res = []

        if "content" in post:
            soup = BeautifulSoup(post["content"], "lxml")
            imgs = soup.find_all("img")
            for img in imgs:
                logging.debug(f"extract img: {img}")
                src = img.get("src", "")
                alt = img.get("alt", "")
                if "(" in alt and ")" in alt:
                    posI = alt.find("(")
                    posF = alt.find(")") + 1
                    title = alt[posI:posF]
                    res.append((src, src, title, alt))
                else:
                    res.append(img.get("data-large-file").split("?")[0])
        elif "attachments" in post:
            for key in post["attachments"]:
                if "URL" in post["attachments"][key]:
                    res.append(post["attachments"][key]["URL"])
        else:
            logging.info("Fail image")
            logging.debug("Fail image %s", post)
            res = []
        return res

    # def obtainPostData(self, i, debug=False):
    #     if not self.posts:
    #         self.setPosts()

    #     post = self.getPost(i)

    #     if post:
    #         logging.debug("Post i: {}, {}".format(i,post))

    #         theTitle = self.getTitle(i)
    #         theLink = self.getLink(i)
    #         firstLink = theLink
    #         if 'content' in post:
    #             content = post['content']
    #         else:
    #             content = theLink
    #         if 'excerpt' in post:
    #             theSummary = post['excerpt']
    #         else:
    #             theSummary = content
    #         theSummaryLinks = content
    #         theImage=self.getImages(i)

    #         theContent=''
    #         comment = ''
    #         theSummaryLinks = ""

    #         if not content.startswith('http'):
    #             soup = BeautifulSoup(content, 'lxml')
    #             link = soup.a
    #             if link:
    #                 firstLink = link.get('href')
    #                 if firstLink:
    #                     if firstLink[0] != 'h':
    #                         firstLink = theLink

    #         if not firstLink:
    #             firstLink = theLink

    #         theLinks = theSummaryLinks
    #         theSummaryLinks = theContent + theLinks

    #         theContent = ""
    #         theSummaryLinks = ""

    #         logging.debug("=========")
    #         logging.debug("Results: ")
    #         logging.debug("=========")
    #         logging.debug("Title:     ", theTitle)
    #         logging.debug("Link:      ", theLink)
    #         logging.debug("First Link:", firstLink)
    #         logging.debug("Summary:   ", content[:200])
    #         logging.debug("Sum links: ", theSummaryLinks)
    #         logging.debug("the Links"  , theLinks)
    #         logging.debug("Comment:   ", comment)
    #         logging.debug("Image;     ", theImage)
    #         logging.debug("Post       ", theTitle + " " + theLink)
    #         logging.debug("==============================================")
    #         logging.debug("")

    #         return (theTitle, theLink, firstLink, theImage, theSummary,
    #                    content, theSummaryLinks, theContent, theLinks, comment)
    #     else:
    #         logging.info("No post")
    #         return (None, None, None, None, None, None, None, None, None, None)


def main():
    import logging
    import sys

    logging.basicConfig(
        stream=sys.stdout, level=logging.DEBUG, format="%(asctime)s %(message)s"
    )

    wordpress_module = moduleWordpress()
    if len(sys.argv) > 1 and (
        sys.argv[1] == "authenticate" or sys.argv[1] == "authorize"
    ):
        wordpress_module.authorize()
        sys.exit(0)

    from socialModules.moduleTester import ModuleTester

    tester = ModuleTester(wordpress_module)
    tester.run()


if __name__ == "__main__":
    main()
