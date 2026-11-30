from importlib import import_module

class ModelRegistry:
    GROUPS = {"structural_modeling":["ERDiagram","UMLClassDiagram","ObjectDiagram","ComponentDiagram","DeploymentDiagram"],"behavioral_modeling":["ActivityDiagram","StateMachineDiagram","UseCaseDiagram"],"interaction_modeling":["SequenceDiagram","CommunicationDiagram","TimingDiagram","InteractionOverviewDiagram"],"process_modeling":["Flowchart","BPMN","DataFlowDiagram","WorkflowDiagram"],"requirements_modeling":["RequirementDiagram","GoalModeling","FeatureModeling"],"mathematical_modeling":["DifferentialEquations","PetriNets","ProbabilisticModels","DynamicSystems"],"knowledge_modeling":["Ontology","KnowledgeGraph","ConceptMap","SemanticNetwork"]}

    @classmethod
    def create(cls,name):
        for folder,names in cls.GROUPS.items():
            if name in names:
                module=import_module('..'+folder+'.'+name,package=__package__)
                return getattr(module,name)()
        raise ValueError('Unknown model type: '+name)
