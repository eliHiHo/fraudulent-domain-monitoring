from shared.logic.sharedglobals import SharedGlobals
from shared.logic.sighandler import SigHandler
import os


class Globals(SharedGlobals):
    SIGHANDLER = None
    WORKER_ID = None
    TRUSTWORTHY_DOMAINS = None

    @staticmethod
    async def init():
        SharedGlobals.init()
        Globals.SIGHANDLER = SigHandler()
        Globals.WORKER_ID = int(os.environ["WORKER_ID"])

        from worker.logic.trustworthy_domains import TrustworthyDomains

        Globals.TRUSTWORTHY_DOMAINS = TrustworthyDomains()

    @staticmethod
    async def close():
        SharedGlobals.close()
