from ..core.GraphModel import GraphModel

class WorkflowDiagram(GraphModel):
    NODE_TYPES = ["Start","Task","Decision","Parallel","End"]
    EDGE_TYPES = ["Flow","Condition"]
