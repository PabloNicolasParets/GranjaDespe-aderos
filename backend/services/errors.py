class NotFoundError(Exception):
    def __init__(self, resource: str):
        self.resource = resource
        super().__init__(resource)


class InvalidOperationError(Exception):
    pass
