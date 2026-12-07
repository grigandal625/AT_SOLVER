import logging
from dataclasses import dataclass
from dataclasses import field
from typing import Any
from typing import Dict
from typing import TypedDict
from typing import Union

from at_krl.core.kb_class import KBClass
from at_krl.core.kb_class import KBInstance
from at_krl.core.kb_class import KBProperty
from at_krl.core.kb_class import TypeOrClassReference
from at_krl.core.kb_reference import KBReference
from at_krl.core.kb_type import KBType
from at_krl.core.kb_value import KBValue
from at_krl.core.knowledge_base import KnowledgeBase
from at_krl.core.simple.simple_reference import SimpleReference
from at_krl.core.simple.simple_value import SimpleValue

from at_solver.evaluations.basic import BasicEvaluator

logger = logging.getLogger(__name__)


class NonFactorDict(TypedDict):
    belief: Union[int, float]
    probability: Union[int, float]
    accuracy: Union[int, float]


class KBValueDict(TypedDict):
    content: Union[str, int, float, bool, None]
    non_factor: Union[NonFactorDict, None]


@dataclass(kw_only=True)
class WorkingMemory:
    env: KBInstance = field(init=False)
    locals: Dict[str, KBValue] = field(init=False, default_factory=dict)
    _requested_references: set[str] = field(init=False, default_factory=set)
    kb: KnowledgeBase

    def create_instance(
        self,
        id: str,
        kb_class: KBClass,
        desc: str = None,
        evaluator: BasicEvaluator | None = None,
        as_property: bool = False,
    ) -> KBInstance:
        evaluator = evaluator or BasicEvaluator(self)
        type = TypeOrClassReference(id=kb_class.id)
        type.target = kb_class
        if as_property:
            instance = KBProperty(id=id, type=type, desc=desc)
        else:
            instance = KBInstance(id=id, type=type, desc=desc)
        if kb_class.properties:
            for prop_def in kb_class.properties:
                if not prop_def.type.fullfiled:
                    raise ValueError(
                        f"Property {prop_def.id} of instance {id}: {kb_class.id} "
                        f"has not fullfiled type reference {prop_def.type.id}"
                    )
                if isinstance(prop_def.type.target, KBClass):
                    prop = self.create_instance(
                        id=prop_def.id, kb_class=prop_def.type.target, evaluator=evaluator, as_property=True
                    )
                else:
                    prop = KBProperty(id=prop_def.id, type=prop_def.type)
                    if prop_def.value:
                        prop.value = evaluator.eval(prop_def.value)
                prop.definition = prop_def
                prop.owner = instance
                instance.properties.append(prop)
        return instance

    def __post_init__(self):
        self.env = self.create_instance("env", self.kb.world)

    def set_value(self, path: str | SimpleReference, value: SimpleValue | Any):
        v = value
        if not isinstance(v, SimpleValue):
            v = KBValue(content=v)
        if isinstance(path, SimpleReference):
            ref = path
        else:
            ref = KBReference.from_simple(KBReference.parse(path))
        if self.ref_is_accessible(ref):
            self.set_value_by_ref(ref, v)
        else:
            key = path
            if isinstance(path, SimpleReference):
                key = path.to_simple().krl
            self.locals[key] = v

    def ref_is_accessible(self, ref: KBReference):
        return self.get_instance_by_ref(ref) is not None

    def set_value_by_ref(self, ref: KBReference, value: SimpleValue):
        inst = self.get_instance_by_ref(ref)
        return self.assign_value(inst, value)

    def assign_value(self, inst: KBInstance, value: SimpleValue) -> KBInstance:
        inst.value = value
        return inst

    def get_instance_by_ref(self, ref: KBReference, env: KBInstance = None) -> KBInstance:
        env = env or self.env

        cached = False

        try:
            ref_upper_path = self._get_ref_upper_path(ref)
            cached = ref_upper_path is not None and ref_upper_path in self._requested_references
        except RuntimeError:
            pass

        if ref.fullfiled and cached:
            if ref.ref is None:
                return ref.target
            ref.ref.owner = ref
            return self.get_instance_by_ref(ref.ref, ref.target)
        for prop in env.properties:
            if prop.id == ref.id:
                ref.target = prop
                try:
                    ref_upper_path = self._get_ref_upper_path(ref)
                    if ref_upper_path is not None:
                        self._requested_references.add(ref_upper_path)
                except RuntimeError:
                    pass  # ref can not be cached
                self._requested_references
                if ref.ref is not None:
                    ref.ref.owner = ref
                    return self.get_instance_by_ref(ref.ref, prop)
                return prop

    @staticmethod
    def _get_ref_upper_path(ref: SimpleReference) -> str | None:
        if not isinstance(ref, SimpleReference):
            return None

        if not isinstance(ref.owner, SimpleReference):
            return ref.id + "-" + str(id(ref))

        upper_path = WorkingMemory._get_ref_upper_path(ref.owner)

        if upper_path is None:
            raise RuntimeError("Bad reference in solver for identify: " + ref.krl)

        return upper_path + "." + ref.id + "-" + str(id(ref))

    def get_value_by_ref(self, ref: KBReference, env: KBInstance = None) -> KBValue:
        env = env or self.env
        instance = self.get_instance_by_ref(ref, env)
        if instance is not None:
            return instance.value
        return self.locals.get(ref.to_simple().krl)

    def get_value(self, path: SimpleReference | str, env: KBInstance = None) -> KBValue:
        env = env or self.env

        ref = path
        if not isinstance(path, SimpleReference):
            ref = KBReference.parse(path)
        return self.get_value_by_ref(ref, env)

    @property
    def all_values_dict(self) -> Dict[str, KBValueDict]:
        res = {}
        if self.env.properties:
            for inst in self.env.properties:
                res.update(self._get_instance_values_dict(inst))
        return res

    def _get_instance_values_dict(self, instance: KBInstance, owner_id: str = None) -> Dict[str, KBValueDict]:
        if isinstance(instance.type.target, KBType):
            key = instance.id
            if owner_id is not None:
                key = owner_id + "." + key
            if isinstance(instance.value, SimpleValue):
                return {key: instance.value.to_representation()}
            else:
                return {}
        else:
            res = {}
            if instance.properties:
                for prop in instance.properties:
                    prop_res = self._get_instance_values_dict(prop, owner_id=instance.id)
                    res.update(prop_res)
            return res
