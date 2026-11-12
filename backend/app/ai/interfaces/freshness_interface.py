class FreshnessInterface:
    def prepare_payload(self, *args, **kwargs):
        raise NotImplementedError
    def estimate_shelf_life(self, *args, **kwargs):
        raise NotImplementedError
