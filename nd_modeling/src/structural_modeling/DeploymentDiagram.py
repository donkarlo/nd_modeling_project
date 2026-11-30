from ..core.GraphModel import GraphModel

class DeploymentDiagram(GraphModel):
    NODE_TYPES = ["Device","Execution Environment","Artifact","Node"]
    EDGE_TYPES = ["Communication Path","Deployment","Dependency"]
