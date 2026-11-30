from ..core.GraphModel import GraphModel

class BPMN(GraphModel):
    NODE_TYPES = ["Start Event","End Event","Task","Gateway","Pool","Lane","Data Object"]
    EDGE_TYPES = ["Sequence Flow","Message Flow","Association"]
