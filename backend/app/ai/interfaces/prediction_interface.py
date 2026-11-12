class PredictionInterface:
    def prepare_payload(self, *args, **kwargs):
        raise NotImplementedError
    def request_prediction(self, *args, **kwargs):
        raise NotImplementedError
