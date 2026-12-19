#!/usr/bin/env python

import email
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate

from socialModules.configMod import *
from socialModules.moduleContent import *

# from socialModules.moduleQueue import *

# import getpass
# import keyring
# import keyrings


class moduleSmtp(Content):  # , Queue):
    def getKeys(self, config):
        SERVER = config.get(self.user, "server")
        USER = config.get(self.user, "user")
        PASSWORD = config.get(self.user, "token")
        PORT = config.get(self.user, "port")

        return (
            SERVER,
            PORT,
            USER,
            PASSWORD,
        )

    def initApi(self, keys):
        self.fromaddr = self.user
        self.server = keys[0]
        self.port = keys[1]
        self.user = keys[2]
        self.password = keys[3]
        self.to = ""

        client = None
        try:
            import ssl

            context = ssl._create_unverified_context()
            client = smtplib.SMTP_SSL(self.server, self.port, context=context)
            # client.starttls() #context=context)
            logging.info(f"{self.indent} User: {self.user}")
            client.login(self.user, self.password)
            logging.info(f"{self.indent} Logging OK")
        except Exception as e:
            logging.warning("SMTP authentication failed!")
            logging.warning(f"Unexpected error: {e}")

        return client

    def _create_html_email(self, subject, link, body_content):
        """Creates an HTML email with a standard template."""
        body_content_br = body_content.replace("\n", "\n<br>")
        return f"""
        <html>
        <head>
            <style>
                body {{ font-family: sans-serif; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ccc; border-radius: 5px; }}
                .header {{ font-size: 1.2em; font-weight: bold; margin-bottom: 10px; }}
                .link {{ margin-bottom: 10px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">Title: {subject}</div>
                <div class="link">Url: <a href="{link}">{link}</a></div>
                <div class="content">
                    {body_content_br}
                </div>
            </div>
        </body>
        </html>
        """

    def publishApiPost(self, *args, **kwargs):
        comment = ""
        post = ""
        link = ""

        # Initialize fromaddr and destaddr with default values
        fromaddr = getattr(self, 'fromaddr', getattr(self, 'user', 'unknown@example.com'))
        destaddr = getattr(self, 'destaddr', getattr(self, 'user', 'unknown@example.com'))

        if args and len(args) == 3:
            post, link, comment = args

            # When using args, we need to create the email message
            subject = post.split("\n")[0] if post else link or "No subject"
            msg_to_send = MIMEMultipart()
            msg_to_send["From"] = fromaddr
            msg_to_send["To"] = destaddr
            msg_to_send["Date"] = formatdate(localtime=True)
            msg_to_send["X-URL"] = link
            msg_to_send["Subject"] = subject

            body_content = comment or post
            htmlDoc = self._create_html_email(subject, link, body_content)
            msg_to_send.attach(MIMEText(htmlDoc, "html"))
        elif kwargs:
            more = kwargs
            thePost = more.get("post", "")
            api = more.get("api", "")
            comment = thePost.get("content", "")
            msg = comment or api.getPostContent(thePost)
            if isinstance(thePost, tuple):
                msg = thePost[1]
            if isinstance(msg, email.message.Message):
                # If the message is already an email.message.Message instance, send it as-is
                msg_to_send = msg
                # Extract fromaddr and destaddr from the existing message if possible
                fromaddr = msg.get('From', self.fromaddr or self.user)
                destaddr = msg.get('To', self.to or self.user)
            else:
                # Otherwise, construct a new email message
                if not isinstance(msg, email.message.Message):
                    post = api.getPostTitle(thePost)
                    link = api.getPostLink(thePost)
                if not post and not link:
                    self.res_dict["error_message"] = "No content or link to send."
                    return self.res_dict

                destaddr = self.to or self.user
                fromaddr = self.fromaddr or self.user
                subject = post.split("\n")[0] if post else link or "No subject"

                msg_to_send = MIMEMultipart()
                msg_to_send["From"] = fromaddr
                msg_to_send["To"] = destaddr
                msg_to_send["Date"] = formatdate(localtime=True)
                msg_to_send["X-URL"] = link
                msg_to_send["Subject"] = subject

                body_content = msg or post
                htmlDoc = self._create_html_email(subject, link, body_content)
                msg_to_send.attach(MIMEText(htmlDoc, "html"))

        try:
            server = self.client
            if not server:
                server = smtplib.SMTP_SSL(self.server, self.port)
                server.login(self.user, self.password)

            res = server.sendmail(fromaddr, destaddr, msg_to_send.as_string())
            self.res_dict["raw_response"] = res

            if not res:  # sendmail returns an empty dict on success
                self.res_dict["success"] = True
                self.res_dict["post_url"] = f"mailto:{destaddr}"
            else:
                self.res_dict["error_message"] = f"SMTP server returned errors: {res}"
        except Exception as e:
            self.res_dict["error_message"] = self.report(
                self.service, f"{post} {link}", post, sys.exc_info()
            )
            self.res_dict["raw_response"] = e

        return self.res_dict

    def getApiPostTitle(self, post):
        """
        Extract title from email post data
        For SMTP, this would typically be the subject line
        """
        if isinstance(post, dict):
            return post.get("subject", post.get("title", ""))
        elif isinstance(post, str):
            # If it's a string, use first line as title
            lines = post.split("\n")
            return lines[0] if lines else post[:50]
        return str(post)[:50]  # Fallback

    def getApiPostLink(self, post):
        """
        Extract link from email post data
        """
        if isinstance(post, dict):
            return post.get("url", post.get("link", ""))
        return ""

    def getPostContent(self, post):
        """
        Extract content from email post data
        """
        if isinstance(post, dict):
            return post.get("content", post.get("body", ""))
        elif isinstance(post, str):
            return post
        return str(post)

    def getPostId(self, post):
        """
        Get post ID for email (could be message ID)
        """
        if isinstance(post, dict):
            return post.get("id", post.get("message_id", ""))
        return ""

    def getSiteTitle(self):
        """
        Get site title for SMTP service
        """
        if hasattr(self, "user") and self.user:
            return f"SMTP ({self.user})"
        return "SMTP Service"

    def testConnection(self):
        """
        Test SMTP connection
        """
        try:
            if self.client:
                resp = self.client.noop()
                return True, f"Connection OK: {resp}"
            else:
                return False, "No client available"
        except Exception as e:
            return False, f"Connection failed: {e}"

    def register_specific_tests(self, tester):
        """Registers SMTP-specific tests with the ModuleTester."""
        tester.add_test("Basic Email", self._test_basic_email)
        tester.add_test("HTML Email", self._test_html_email)

    def get_user_info(self, client):
        if hasattr(self, "user"):
            return f"User: {self.user}"
        return "User: Unknown"

    def get_post_id_from_result(self, result):
        return None

    def _test_basic_email(self, api_src):
        """Tests sending a basic email."""
        print("\n=== Testing Basic Email ===")
        title = "Test Email from moduleSmtp"
        link = "https://example.com/test"
        comment = "This is a test email sent from the SMTP module."
        text_file = input(
            "Text file to send as the email body (leave empty for default): "
        ).strip()

        if text_file:
            try:
                with open(text_file, encoding="utf-8") as file_handle:
                    comment = file_handle.read()
            except OSError as error:
                print(f"Could not read text file {text_file}: {error}")
                return

        print("Sending email:")
        print(f"  Title: {title}")
        print(f"  Link: {link}")
        print(f"  Comment: {comment}")

        result = api_src.publishPost(title, link, comment)
        print(f"Result: {result}")

    def _test_html_email(self, api_src):
        """Tests sending an HTML email."""
        print("\n=== Testing HTML Email ===")
        title = "HTML Test Email"
        link = "https://example.com/html-test"
        htmlContent = """
        <html>
        <body>
            <h2>Test HTML Email</h2>
            <p>This is a <strong>test email</strong> with HTML content.</p>
            <ul>
                <li>Item 1</li>
                <li>Item 2</li>
                <li>Item 3</li>
            </ul>
            <p>Link: <a href="https://example.com/html-test">Click here</a></p>
            <hr>
            <p><em>Sent from moduleSmtp test</em></p>
        </body>
        </html>
        """

        print("Sending HTML email:")
        print(f"  Title: {title}")
        print(f"  Link: {link}")
        print(f"  HTML content length: {len(htmlContent)} chars")

        result = api_src.publishPost(title, link, htmlContent)
        print(f"Result: {result}")


def main():
    """
    Main function for testing moduleSmtp functionality using ModuleTester.
    """
    logging.basicConfig(
        stream=sys.stdout, level=logging.INFO, format="%(asctime)s %(message)s"
    )

    from socialModules.moduleTester import ModuleTester

    smtp_module = moduleSmtp()
    tester = ModuleTester(smtp_module)
    tester.run()


if __name__ == "__main__":
    main()
