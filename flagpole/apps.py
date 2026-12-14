import os
import sys

from django.apps import AppConfig


class FlagpoleConfig(AppConfig):
    name = "flagpole"

    def ready(self):
        # Only in the process that actually serves requests: not in tests, the shell or
        # migrations, and not in runserver's file-watching parent (RUN_MAIN marks the child).
        # A production server would start it from its own entry point instead.
        if "runserver" in sys.argv and os.environ.get("RUN_MAIN") == "true":
            from . import push

            push.start()
