from ..core.GraphModel import GraphModel

class RequirementDiagram(GraphModel):
    NODE_TYPES = ["Requirement","Component","Test Case"]
    EDGE_TYPES = ["Derive","Satisfy","Verify","Refine","Trace"]
