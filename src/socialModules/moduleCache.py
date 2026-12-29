# Queue [cache] files name is composed of a dot, followed by the path of the
# URL, followed by the name of the social network and the name of the user for
# posting there.
# The filename ends in .queue
# For example:
#    .my.blog.com_twitter_myUser.queue
# This file stores a list of pending posts stored as an array of posts as
# returned by moduleRss
# (https://github.com/fernand0/scripts/blob/master/moduleRss
#  obtainPostData method.

import importlib
import pickle
import sys

importlib.reload(sys)
from crontab import CronTab

from socialModules.configMod import *
from socialModules.moduleContent import *

# from socialModules.moduleQueue import *


class moduleCache(Content):  # ,Queue):
    def __init__(self, indent=""):
        super().__init__(indent)
        self.postaction = "delete"

    def getApiDst(self):
        api = self.apiDst
        # if hasattr(self, 'auxClass'):
        #     myModule = f"module{self.auxClass.capitalize()}"
        #     importlib.import_module(myModule)
        #     mod = sys.modules.get(myModule)
        #     cls = getattr(mod, myModule)
        #     myModule = f"{self.indent} {cls}"
        #     api = cls()
        return api

    def getUser(self):
        return self.user

    def getCacheUser(self):
        """Return destination service and user so cache entries are distinguishable."""
        cache_user = self.getUser() or self.getNick()
        if hasattr(self, "apiDst") and self.apiDst:
            dst_service = (self.apiDst.getService() or "").lower()
            dst_user = self.apiDst.getUser() or self.apiDst.getNick() or ""
            if dst_service or dst_user:
                cache_user = f"{dst_service}:{dst_user}" if dst_user else dst_service
        return cache_user

    def getProfileR(self, rule):
        msgLog = f"{self.indent} getProfileR {rule}"
        logMsg(msgLog, 2, False)
        return rule[2:]

    def setPostsType(self, postsType):
        # FIXME. Is this ok?
        if postsType == "posts":
            self.postsType = "cache"
        else:
            self.postsType = postsType

    def getPostsType(self):
        return "posts"

    # def fileNameBase(self, dst=None):
    #     # FIXME: we should avoid this?
    #     indent = f"{self.indent}  "
    #     msgLog = f"{indent} Start fileNameBase (c)"
    #     logMsg(msgLog, 2, False)
    #     myDst = dst
    #     if hasattr(self, "fileName") and self.fileName:
    #         fileName = self.fileName
    #     else:
    #         src = self
    #         typeSrc = "posts"
    #         typeDst = "posts"

    #         # nameSrc = type(src).__name__
    #         nameSrc = src.getNameModule()

    #         # self.setNick()
    #         # user = self.getNick()
    #         user = self.apiSrc.getNick()
    #         logging.info(f"Userrrrrrr: {user} - {self.getUser()}")
    #         if user.startswith('http'):
    #             user = extract_nick_from_url(user)
    #         # self.setServiceAux()
    #         service = self.apiSrc.getService()

    #         userD = self.apiDst.getUser()
    #         serviceD = self.apiDst.getService()
    #         # userD = self.src[1][3]
    #         # serviceD = self.src[1][2]
    #         nameDst = serviceD.capitalize()

    #         fileName = (
    #             f"{nameSrc}_{typeSrc}_"
    #             f"{user}_{service}__"
    #             f"{nameDst}_{typeDst}_"
    #             f"{userD}_{serviceD}"
    #         )
    #         fileName = f"{DATADIR}/{fileName.replace('/','-').replace(':','-')}"
    #         self.fileName = fileName

    #     msgLog = f"{indent} End fileNameBase"
    #     logMsg(msgLog, 2, False)
    #     return fileName

    def initApi(self, keys):
        self.user = self.src[2]
        self.service = "Cache"
        self.postaction = "delete"
        self.postsType = "posts"
        self.url = ""
        self.socialNetwork = ""
        # logging.info(f"Src: {self.src}")
        self.nick = self.user
        self.apiDst = getModule(self.src[1][2], f"{self.indent}  (c)")
        self.apiDst.setUser(self.src[1][3])
        self.apiSrc = getModule(self.src[0], f"{self.indent}  (c)")
        # logging.info(f"{self.indent} srcClass: {self.apiSrc}")
        self.apiSrc.setUrl(self.src[2])
        self.apiSrc.setUser()
        self.apiSrc.setNick()
        # logging.info(f"{self.indent} Dst: {self.apiDst.getUser()}")
        # logging.info(f"{self.indent} Dst: {self.apiDst.getNick()}")
        # logging.info(f"{self.indent} Dst: {self.apiDst.getName()}")
        # logging.info(f"{self.indent} Src: {self.apiSrc.getUser()}")
        # logging.info(f"{self.indent} Src: {self.apiSrc.getNick()}")
        # logging.info(f"{self.indent} Src: {self.apiSrc.getUrl()}")
        # FIXME. Do we need three?

        # We are instatiating (but not configuring) the aux api
        self.fileName = ""
        self.res_dict = {
            "success": False,
            "post_url": "",
            "raw_response": None,
            "error_message": "",
        }

        return self

    def getKeys(self, config):
        return None

    def setApiDrafts(self, **kwargs):
        #msgLog = f"{self.indent} setApiDrafts"
        # Every cache is the same, even the origin are drafts ??
        return self.setApiPosts()

    def setApiCache(self, **kwargs):
        return self.setApiPosts()

    def setApiPosts(self, **kwargs):
        self.indent = f"{self.indent} "
        msgLog = f"{self.indent} Start setApiPosts"
        logMsg(msgLog, 2, False)
        # fileNameQ = f"{self.fileNameBase(self.apiDst)}.queue"
        #  #FIXME: This fileNameBase must be replaced
        if hasattr(self, "action") and self.action[0] == "cache":
            fileNameQ = f"{DATADIR}/{self.dst_fileName}.queue"
        else:
            fileNameQ = f"{DATADIR}/{self.fileName}.queue"
        msgLog = f"{self.indent} File: %s" % fileNameQ
        logMsg(msgLog, 2, False)
        listP = []
        try:
            resFile = checkFile(fileNameQ, f"{self.indent} ")
            # logMsg(f"{self.indent}  {msgLog}", 2, 0)
            if "OK" in resFile:
                with open(fileNameQ, "rb") as f:
                    try:
                        listP = pickle.load(f)
                    except:
                        msgLog = "Problem loading data"
                        self.report(self.service, msgLog, "", "")
            else:
                self.report(self.service, msgLog, "", "")
        except:
            msgLog = f"Some problem with file {fileNameQ}"
            self.report(self.service, msgLog, "", sys.exc_info())
            listP = []

        # msgLog = f"{self.indent} listP: {listP}"
        # logMsg(msgLog, 2, False)

        msgLog = f"{self.indent} End setApiPosts"
        logMsg(msgLog, 2, False)
        self.indent = self.indent[:-1]

        return listP

    def getMax(self):
        maxVal = 0
        if hasattr(self, "max"):  # and self.max:
            maxVal = int(self.max)
        # msgLog = f"{self.indent} maxVal {maxVal}"
        # logMsg(msgLog, 2, False)
        self.setPosts()
        lenMax = len(self.getPosts())
        # msgLog = f"{self.indent} len {lenMax}"
        # logMsg(msgLog, 2, False)
        num = 1
        if maxVal > 1:
            num = maxVal - lenMax
        if num < 0:
            num = 0
        # msgLog = f"{self.indent} num {num}"
        # logMsg(msgLog, 2, False)
        return num

    def getPosNextPost(self, apiDst=None):
        # cache always shows the first item
        # Some standard contition?
        posLast = 1
        return posLast

    def getHoursSchedules(self, command=None):
        return self.schedules[0].hour.render()

    def getSchedules(self, command=None):
        return self.schedules

    def setSchedules(self, command=None):
        self.setProfile(self.service)
        profile = self.getProfile()
        msgLog = "Profile %s" % profile
        logMsg(msgLog, 2, False)

        profile.id = profile["id"]
        profile.profile_id = profile["service_id"]
        schedules = profile.schedules
        if schedules:
            self.schedules = schedules
        else:
            self.schedules = None
        # print(self.schedules[0]['times'])
        # print(len(self.schedules[0]['times']))

    def setSchedules(self, command):
        schedules = CronTab(user=True)
        self.crontab = schedules
        self.schedules = []
        schedules = schedules.find_command(command)
        for sched in schedules:
            # print(sched.minute, sched.hour)
            self.schedules.append(sched)

    def addSchedules(self, times):
        myTimes = self.schedules[0].hour
        print("sched", self.schedules[0].render())
        for time in times:
            print(time)
            hour = time.split(":")[0]
            if int(hour) not in myTimes:
                myTimesS = str(myTimes)
                print(myTimes)
                myTimesS = myTimesS + "," + str(hour)
                self.schedules[0].hour.also.on(str(hour))
            self.crontab.write()

    def delSchedules(self, times):
        myTimes = self.schedules[0].hour
        timesI = []
        for time in times:
            timesI.append(int(time.split(":")[0]))
        print("my", myTimes)
        print("myI", timesI)

        myNewTimes = []
        for time in myTimes:
            print("time", time)
            if time not in timesI:
                myNewTimes.append(time)

        print("myN", myNewTimes)
        self.schedules[0].hour.clear()
        for time in myNewTimes:
            self.schedules[0].hour.also.on(str(time))
        print(self.schedules[0].hour)
        self.crontab.write()

    def addPosts(self, listPosts):
        # FIXME validate the type of date of the posts we are adding.
        link = ""
        if listPosts:
            if not self.getPosts():
                self.setPosts()
            posts = self.getPosts()
            # logging.info(f"a Posts: {posts} listP: {listPosts}")
            for pp in listPosts:
                posts.append(pp)
            # for i, pp in enumerate(posts):
            #    print(i, pp)
            #    link = pp[1]
            self.assignPosts(posts)
            # for i,p in enumerate(posts):
            #    print(i, self.getPostTitle(p), self.getPostLink(p))
            self.updatePostsCache()
        link = self.getPostLink(listPosts[-1])
        return link

    def updatePosts(self, src):
        if hasattr(self, "action") and self.action[0] == "cache":
            fileNameQ = f"{DATADIR}/{self.dst_fileName}.queue"
        else:
            fileNameQ = f"{DATADIR}/{self.fileName}.queue"
        # if self.fileName:
        #     fileName = self.fileName
        # else:
        #     fileName = self.fileNameBase(self)
        # fileNameQ = f"{fileName}.queue"

        with open(fileNameQ, "wb") as f:
            posts = self.getPosts()
            pickle.dump(posts, f)

        msgLog = f"{self.indent} Writing in {fileNameQ}"
        logMsg(msgLog, 2, False)
        # msgLog = ("Posts: {}".format(str(self.getPosts())))

        return "Ok"

    def updatePostsCache(self):
        # fileNameQ = fileNamePath(self.url,
        #         (self.socialNetwork, self.nick)) + ".queue"
        # fileNameQ = f"{self.fileNameBase(None)}.queue"
        if hasattr(self, "action") and self.action[0] == "cache":
            fileNameQ = f"{DATADIR}/{self.dst_fileName}.queue"
        else:
            fileNameQ = f"{DATADIR}/{self.fileName}.queue"

        # if hasattr(self, 'fileName'):
        #    fileNameQ = f"{self.fileName}.queue"
        # elif hasattr(self, "socialNetwork"):
        #    url = self.getUrl()
        #    service = self.socialNetwork
        #    nick = self.nick
        # else:
        #    service = self.getService()
        #    nick = self.getUser()

        # msgLog = (f"{self.indent} Url: {url} service {service} nick {nick}")
        # logMsg(msgLog, 2, False)
        msgLog = f"{self.indent} File Queue: {fileNameQ}"
        logMsg(msgLog, 2, False)
        # msgLog = ("Posts antes: {}".format(str(self.getPosts())))

        msgLog = f"{self.indent} Writing in {fileNameQ}"
        logMsg(msgLog, 2, False)

        with open(fileNameQ, "wb") as f:
            posts = self.getPosts()
            # msgLog = f"{self.indent} Posts updating {self.service} {posts}"
            # logMsg(msgLog, 2, False)
            pickle.dump(posts, f)

        # msgLog = (f"Posts: {str(self.getPosts())}")

        return "Ok"

    # def extractDataMessage(self, i):
    #     logging.info("Service %s"% self.service)
    #     (theTitle, theLink, firstLink, theImage, theSummary, content, theSummaryLinks, theContent, theLinks, comment) = (None, None, None, None, None, None, None, None, None, None)

    #     if i < len(self.getPosts()):
    #         messageRaw = self.getPosts()[i]

    #         theTitle = messageRaw[0]
    #         theLink = messageRaw[1]

    #         theLinks = None
    #         content = messageRaw[4]
    #         theContent = None
    #         firstLink = theLink
    #         theImage = messageRaw[3]
    #         theSummary = content

    #         theSummaryLinks = content
    #         comment = None

    #     return (theTitle, theLink, firstLink, theImage, theSummary, content, theSummaryLinks, theContent, theLinks, comment)

    def setPostLink(self, post, newLink):
        logging.info(f"{self.indent} setPostLink ")
        # FIXME. This should be similar to setPostTitle
        if post:
            post = self.apiSrc.setPostLink(post, newLink)
            # if hasattr(self, 'auxClass'):
            #     myModule = f"module{self.auxClass.capitalize()}"
            #     importlib.import_module(myModule)
            #     mod = sys.modules.get(myModule)
            #     cls = getattr(mod, myModule)
            #     api = cls(self.indent)
            #     apiCmd = getattr(api, 'setPostLink')
            #     post  = apiCmd(post, newLink)
            # # else:
            # #     # Old style
            # #     title = post[0]
            return post

    def setPostTitle(self, post, newTitle):
        if post:
            post = self.apiSrc.setPostTitle(post, newTitle)
            # if hasattr(self, 'auxClass'):
            #     myModule = f"module{self.auxClass.capitalize()}"
            #     import importlib
            #     importlib.import_module(myModule)
            #     mod = sys.modules.get(myModule)
            #     cls = getattr(mod, myModule)
            #     api = cls(self.indent)
            #     apiCmd = getattr(api, 'setPostTitle')
            #     post  = apiCmd(post, newTitle)
            # # else:
            # #     # Old style
            # #     title = post[0]
            return post

    def getApiPostTitle(self, post):
        # self.indent = f"{self.indent} "
        # msgLog = (f"{self.indent} Start getPostTitle.")
        # logMsg(msgLog, 2, False)
        title = ""
        if post:
            title = self.apiSrc.getPostTitle(post)
            # if hasattr(self, 'auxClass'):
            #     # msgLog = (f"{self.indent} auxClass: {self.auxClass}")
            #     # logMsg(msgLog, 2, False)
            #     if isinstance(self.auxClass, str):
            #         myModule = f"module{self.auxClass.capitalize()}"
            #         import importlib
            #         importlib.import_module(myModule)
            #         mod = sys.modules.get(myModule)
            #         cls = getattr(mod, myModule)
            #         api = cls(self.indent)
            #     else:
            #         api = self.auxClass
            #     logging.debug(f"  Api: {api}")
            #     logging.debug(f"  Post: {post}")
            #     apiCmd = getattr(api, 'getPostTitle')
            #     title  = apiCmd(post)
            # else:
            #     # Old style
            #     title = post[0]
        # msgLog = (f"{self.indent} End getPostTitle.")
        # logMsg(msgLog, 2, False)
        # self.indent = self.indent[:-1]
        return title

    def getApiPostLink(self, post):
        # self.indent = f"{self.indent} "
        # msgLog = (f"{self.indent} Start getPostLink.")
        # logMsg(msgLog, 2, False)
        link = ""
        if post:
            link = self.apiSrc.getPostLink(post)
            # if hasattr(self, 'auxClass'):
            #     if isinstance(self.auxClass, str):
            #         myModule = f"module{self.auxClass.capitalize()}"
            #         import importlib
            #         importlib.import_module(myModule)
            #         mod = sys.modules.get(myModule)
            #         cls = getattr(mod, myModule)
            #         api = cls(self.indent)
            #     else:
            #         api = self.auxClass
            #     apiCmd = getattr(api, 'getPostLink')
            #     link = apiCmd(post)
            # else:
            #     link = post[1]
        # msgLog = (f"{self.indent} End getPostLink.")
        # logMsg(msgLog, 2, False)
        # self.indent = self.indent[:-1]
        return link

    def getPostContentHtml(self, post):
        content = ""
        if post:
            content = self.apiSrc.getPostContentHtml(post)
            # if hasattr(self, 'auxClass'):
            #    myModule = f"module{self.auxClass.capitalize()}"
            #    import importlib
            #    importlib.import_module(myModule)
            #    mod = sys.modules.get(myModule)
            #    cls = getattr(mod, myModule)
            #    api = cls(self.indent)
            #    apiCmd = getattr(api, 'getPostContentHtml')
            #    content  = apiCmd(post)
            # else:
            #    content = post[4]
        return content

    def editApiLink(self, post, newLink=""):
        # oldLink = self.getPostLink(post)
        # idPost = self.getLinkPosition(oldLink)
        # oldTitle = self.getPostTitle(post)
        self.setPostLink(post, newLink)
        self.updatePostsCache()
        # if hasattr(self, 'auxClass'):
        #     myModule = f"module{self.auxClass.capitalize()}"
        #     import importlib
        #     importlib.import_module(myModule)
        #     mod = sys.modules.get(myModule)
        #     cls = getattr(mod, myModule)
        #     api = cls(self.indent)
        #     apiCmd = getattr(api, 'editApiLink')
        #     content  = apiCmd(post, newLink)
        # else:
        #     post = post[:1] + ( newLink, ) + post[2:]

    def editApiTitle(self, post, newTitle=""):
        # oldLink = self.getPostLink(post)
        # idPost = self.getLinkPosition(oldLink)
        oldTitle = self.getPostTitle(post)
        if not newTitle:
            newTitle = self.reorderTitle(oldTitle)
        self.setPostTitle(post, newTitle)
        self.updatePostsCache()
        # FIXME. Twice?

    def insert(self, j, text):
        msgLog = f"{self.indent} Inserting {text}"
        logMsg(msgLog, 2, False)
        posts = self.getPosts()
        # We do not use j, Maybe in the future.
        # logging.info(f"posts {posts}")
        if (j >= 0) and (j < len(posts)):
            textS = text.split(" http")
            post = (textS[0], "http" + textS[1], "", "", "", "", "", "", "", "")
            self.assignPosts(posts[:j] + [post] + posts[j:])
            self.updatePostsCache()

    def publishNextPost(self, apiSrc):
        # We just store the post, we need more information than the title,
        # link and so on.
        reply = ""
        msgLog = f"{self.indent} publishing next post in {self.service}"
        logMsg(msgLog, 1, False)
        try:
            post = apiSrc.getNextPost()
            if post:
                res = self.publishApiPost(api=self, post=post)
                reply = self.processReply(res)
            else:
                reply = "No posts available"
        except:
            reply = self.report(self.service, apiSrc, post, sys.exc_info())

        return reply

    def publishApiPost(self, *args, **kwargs):
        # Reset res_dict for this publication attempt
        self.res_dict = {
            "success": False,
            "post_url": "",
            "raw_response": None,
            "error_message": "",
        }

        title = ""
        link = ""
        post_to_cache = None
        api_src = None

        if args and len(args) == 3:
            title, link, comment = args
        if kwargs:
            more = kwargs
            api_src = more.get("api")
            post_to_cache = more.get("post")
            if post_to_cache and api_src:
                title = self.getPostTitle(post_to_cache)
                link = self.getPostLink(post_to_cache)
            elif post_to_cache:
                # Fallback if api_src is not provided but post is
                title = post_to_cache[0] if isinstance(post_to_cache, tuple) and len(post_to_cache) > 0 else ""
                link = post_to_cache[1] if isinstance(post_to_cache, tuple) and len(post_to_cache) > 1 else ""

        if not post_to_cache:
            self.res_dict["error_message"] = "No post provided to cache."
            return self.res_dict

        try:
            self.setPosts()
            posts = self.getPosts()
            posts.append(post_to_cache)
            self.assignPosts(posts)

            update_result = self.updatePosts(api_src) # api_src can be None here

            self.res_dict["success"] = True
            self.res_dict["post_url"] = link # The "post_url" for cache can be the link of the item
            self.res_dict["raw_response"] = update_result
        except Exception as e:
            error_report = self.report(self.service, kwargs, "", sys.exc_info())
            self.res_dict["error_message"] = f"Error caching post: {error_report} - {e}"
            self.res_dict["raw_response"] = sys.exc_info()

        return self.res_dict

    def getPostId(self, post):
        idPost = ""
        if post:
            idPost = self.apiSrc.getPostId(post)
            # if hasattr(self, 'auxClass'):
            #    myModule = f"module{self.auxClass.capitalize()}"
            #    import importlib
            #    importlib.import_module(myModule)
            #    mod = sys.modules.get(myModule)
            #    cls = getattr(mod, myModule)
            #    api = cls(self.indent)
            #    apiCmd = getattr(api, 'getPostId')
            #    idPost  = apiCmd(post)
            # else:
            #    # Old style
            #    link = self.getPostLink(post)
            #    idPost = self.getLinkPosition(link)
        return idPost

    def deleteApiCache(self, idPost):
        # In caches drafts == posts
        # There is a problem because the origin is a draft in some cases and
        # posts in others. #FIXME ?
        return self.deleteApiPosts(idPost)

    def deleteApiDrafts(self, idPost):
        # In caches drafts == posts
        # There is a problem because the origin is a draft in some cases and
        # posts in others. #FIXME ?
        return self.deleteApiPosts(idPost)

    def deleteApiPosts(self, idPost):
        # FIXME ??
        if isinstance(idPost, str):
            # FIXME
            idPost = self.getIdPosition(idPost)

        # msgLog = (f"{self.indent} id: {idPost}")
        # logMsg(msgLog, 2, False)
        self.deleteApi(idPost)
        return f"OK. Deleted post {idPost}"

    def deleteApiNextPost(self):
        i = 0
        self.deleteApi(i)
        return f"OK. Deleted post {i}"

    # def publishh(self, j):
    #     logging.info(">>>Publishing %d"% j)
    #     post = self.obtainPostData(j)
    #     logging.info(">>>Publishing {post[0]} in {self.service} user {self.nick}")
    #     api = getApi(self.service, self.nick)
    #     comment = ''
    #     title = post[0]
    #     link = post[1]
    #     comment = ''
    #     update = api.publishPost(title, link, comment)
    #     logging.info("Publishing title: %s" % title)
    #     logging.info("Social network: %s Nick: %s" % (self.service, self.nick))
    #     posts = self.getPosts()
    #     if (not isinstance(update, str)
    #             or (isinstance(update, str) and update[:4] != "Fail")):
    #         self.assignPosts(posts[:j] + posts[j+1:])
    #         logging.debug("Updating %s" % posts)
    #         self.updatePostsCache()
    #         logging.debug("Update ... %s" % str(update))
    #         if ((isinstance(update, str) and ('text' in update))
    #                 or (isinstance(update, bytes) and (b'text' in update))):
    #             update = update['text']
    #         if type(update) == tuple:
    #             update = update[1]['id']
    #             # link: https://www.facebook.com/[name]/posts/[second part of id]
    #     logging.info("Update before return %s"% update)
    #     return(update)

    def delete(self, j):
        # Not sure
        return self.deleteApi(j)

    def deleteApi(self, j):
        # msgLog = (f"{self.indent} Deleting: {j}")
        # logMsg(msgLog, 1, False)
        posts = self.getPosts()
        # logging.debug(f"Posts antes: {posts}")
        # logging.debug(f"Posts .antes: {self.getPosts()}")
        posts = posts[:j] + posts[j + 1 :]
        # logging.debug(f"Posts despues: {posts}")
        # logging.debug(f"Posts .despues: {self.getPosts()}")
        self.assignPosts(posts)
        # logging.debug(f"Posts + despues: {posts}")
        # logging.debug(f"Posts + .despues: {self.getPosts()}")
        self.updatePostsCache()

        return f"Deleted: {j}"

    # def obtainPostData(self, i, debug=False):
    #     if not self.posts:
    #         self.setPosts()

    #     posts = self.getPosts()

    #     if not posts:
    #         return None
    #     post = posts[i]
    #     return post

    def copy(self, j, dest):
        msgLog = f"{self.indent} Copying {j} to {dest}"
        logMsg(msgLog, 1, False)
        posts = self.getPosts()
        post = posts[j : j + 1]
        msgLog = f"Copying: {self.getPostTitle(post)}"
        logMsg(msgLog, 1, False)
        msgLog = f"Destination: {dest}"
        logMsg(msgLog, 1, False)
        # msgLog = (f"Posts: {posts}")
        # msgLog = (f"Post: {post}")

        # yield f"src: {src}"

        return "%s" % dest.addPosts(post)

        if j > k:
            for i in range(j - 1, k - 1, -1):
                posts[i + 1] = posts[i]
        elif j < k:
            for i in range(j, k):
                posts[i] = posts[i + 1]

        posts[k] = post
        self.assignPosts(posts)
        self.updatePostsCache()
        msgLog = f"{self.indent} Moved {self.getPostTitle(post)}"
        logMsg(msgLog, 1, False)
        return "%s" % self.getPostTitle(post)

    def move(self, j, dest):
        k = int(dest)
        msgLog = f"{self.indent} Moving %d to %d" % (j, k)
        logMsg(msgLog, 1, False)
        posts = self.getPosts()
        post = posts[j]
        msgLog = f"{self.indent} Moving {self.getPostTitle(post)}"
        logMsg(msgLog, 1, False)
        if j > k:
            for i in range(j - 1, k - 1, -1):
                posts[i + 1] = posts[i]
        elif j < k:
            for i in range(j, k):
                posts[i] = posts[i + 1]

        posts[k] = post
        self.assignPosts(posts)
        self.updatePostsCache()
        msgLog = f"{self.indent} Moved {self.getPostTitle(post)}"
        logMsg(msgLog, 1, False)
        return f"{self.getPostTitle(post)}"

    # def processReply(self, reply):

    def register_specific_tests(self, tester):
        tester.add_test("Edit post title", self.test_edit_title)
        tester.add_test("Edit post link", self.test_edit_link)
        tester.add_test("Show post content", self.test_show_post)

    def _select_post(self, apiSrc):
        apiSrc.setPosts()
        posts = apiSrc.getPosts()
        if not posts:
            print("No posts in cache")
            return None, None

        for i, post in enumerate(posts):
            print(f"{i}) {apiSrc.getPostTitle(post)} - {apiSrc.getPostLink(post)}")

        try:
            pos = int(input("Which post? "))
            if 0 <= pos < len(posts):
                return posts[pos], pos
            else:
                print("Invalid selection")
                return None, None
        except (ValueError, IndexError):
            print("Invalid input")
            return None, None

    def test_edit_title(self, apiSrc):
        post, pos = self._select_post(apiSrc)
        if not post:
            return

        new_title = input("New title? ")
        apiSrc.editApiTitle(post, new_title)
        print("Title updated")

    def test_edit_link(self, apiSrc):
        post, pos = self._select_post(apiSrc)
        if not post:
            return

        new_link = input("New link? ")
        apiSrc.editApiLink(post, new_link)
        print("Link updated")

    def test_show_post(self, apiSrc):
        post, pos = self._select_post(apiSrc)
        if not post:
            return

        print(f"Title: {apiSrc.getPostTitle(post)}")
        print(f"Link: {apiSrc.getPostLink(post)}")
        print(f"Content: {apiSrc.getPostContent(post)}")

    def _select_post(self, apiSrc):
        apiSrc.setPosts()
        posts = apiSrc.getPosts()
        if not posts:
            print("No posts in cache")
            return None, None

        for i, post in enumerate(posts):
            print(f"{i}) {apiSrc.getPostTitle(post)} - {apiSrc.getPostLink(post)}")

        try:
            pos = int(input("Which post? "))
            if 0 <= pos < len(posts):
                return posts[pos], pos
            else:
                print("Invalid selection")
                return None, None
        except (ValueError, IndexError):
            print("Invalid input")
            return None, None

    def test_edit_title(self, apiSrc):
        post, pos = self._select_post(apiSrc)
        if not post:
            return

        new_title = input("New title? ")
        apiSrc.editApiTitle(post, new_title)
        print("Title updated")

    def test_edit_link(self, apiSrc):
        post, pos = self._select_post(apiSrc)
        if not post:
            return

        new_link = input("New link? ")
        apiSrc.editApiLink(post, new_link)
        print("Link updated")

    def get_user_info(self, client):
        return self.getUser()

    def get_post_id_from_result(self, result):
        return result


def main():
    logging.basicConfig(
        stream=sys.stdout, level=logging.INFO, format="%(asctime)s %(message)s"
    )

    from socialModules.moduleTester import ModuleTester

    cache_module = moduleCache()
    tester = ModuleTester(cache_module)
    tester.run()


if __name__ == "__main__":
    main()
