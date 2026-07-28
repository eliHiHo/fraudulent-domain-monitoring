from shared.logic.sharedglobals import SharedGlobals
from shared.logic.sighandler import SigHandler
from server.logic.config import Config


class Globals(SharedGlobals):
    SIGHANDLER = None
    TRUSTWORTHY_DOMAINS_LIST = None
    SCHEDULER = None

    @staticmethod
    def init():
        SharedGlobals.init()
        Globals.SIGHANDLER = SigHandler()

        with open(Config.TRUSTWORTHY_DOMAINS_CSV) as f:
            next(f)  # "domain"
            Globals.TRUSTWORTHY_DOMAINS_LIST = [line.strip() for line in f]
        print(
            f"Found {len(Globals.TRUSTWORTHY_DOMAINS_LIST)} trustworthy domains",
            flush=True,
        )
