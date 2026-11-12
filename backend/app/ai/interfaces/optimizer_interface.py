class OptimizerInterface:
    def prepare_payload(self, *args, **kwargs):
        raise NotImplementedError
    def request_optimization(self, *args, **kwargs):
        raise NotImplementedError
