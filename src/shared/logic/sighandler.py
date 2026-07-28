import signal


class SigHandler:
    # https://stackoverflow.com/a/41753517
    run = True

    def sig_handler(self, signum, frame):
        self.run = False

    def __init__(self):
        signal.signal(signal.SIGINT, self.sig_handler)
        signal.signal(signal.SIGTERM, self.sig_handler)
