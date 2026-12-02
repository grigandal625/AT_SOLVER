from typing import Union

from pydantic import BaseModel


class WMItemModel(BaseModel):
    ref: str
    value: Union[str, int, float, bool, None]
    belief: Union[int, float, None]
    probability: Union[int, float, None]
    accuracy: Union[int, float, None]


class KBValueModel(BaseModel):
    content: Union[str, int, float, bool, None]
    non_factor: Union["NonFactorModel", None]


class NonFactorModel(BaseModel):
    belief: Union[int, float]
    probability: Union[int, float]
    accuracy: Union[int, float]


class ForwardStepModel(BaseModel):
    initial_wm_state: dict[str, KBValueModel]
    final_wm_state: dict[str, KBValueModel]
    conflict_rules: list[str]
    selected_rule: str
    fired_rules: list[str]
    rule_condition_value: Union[int, float, str, bool, None]


class SelectGoalStepModel(BaseModel):
    initial_wm_state: dict[str, KBValueModel]
    final_goal: str
    final_goal_stack: list[str]
    current_goal: str
    current_goal_stack: list[str]


class ReachGoalStepModel(BaseModel):
    initial_wm_state: dict[str, KBValueModel]
    final_wm_state: dict[str, KBValueModel]
    conflict_rules: list[str]
    selected_rule: str
    fired_rules: list[str]
    rule_condition_value: Union[int, float, str, bool, None]

    final_goal: str
    final_goal_stack: list[str]
    current_goal: str
    current_goal_stack: list[str]


class TraceModel(BaseModel):
    steps: list[
        Union[
            ForwardStepModel,
            SelectGoalStepModel,
            ReachGoalStepModel,
        ]
    ]


class RunResultModel(BaseModel):
    wm: dict[str, KBValueModel]
    trace: TraceModel
