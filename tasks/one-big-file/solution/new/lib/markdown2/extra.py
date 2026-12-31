"""The base class of the extras"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Collection
from typing import Optional, TYPE_CHECKING, Union

from .stages import Stage

if TYPE_CHECKING:
    from .converter import Markdown


class Extra(ABC):
    _registry: dict[str, type['Extra']] = {}
    _exec_order: dict[Stage, tuple[list[type['Extra']], list[type['Extra']]]] = {}

    name: str
    '''
    An identifiable name that users can use to invoke the extra
    in the Markdown class
    '''

    order: tuple[Collection[Union[Stage, str, type['Extra']]], Collection[Union[Stage, str, type['Extra']]]]
    '''
    Tuple of two iterables containing the stages/extras this extra will run before and
    after, respectively. An extra can also be given by its name. If there is none with that
    name, it's left out
    '''

    def __init__(self, md: Markdown, options: Optional[dict]):
        '''
        Args:
            md: An instance of `Markdown`
            options: a dict of settings to alter the extra's behaviour
        '''
        self.md = md
        self.options = options if options is not None else {}

    @classmethod
    def deregister(cls):
        '''
        Removes the class from the extras registry and unsets its execution order.
        '''
        if cls.name in cls._registry:
            del cls._registry[cls.name]

        for exec_order in Extra._exec_order.values():
            # find everywhere this extra is mentioned and remove it
            for section in exec_order:
                while cls in section:
                    section.remove(cls)

    @classmethod
    def register(cls):
        '''
        Registers the class for use with `Markdown` and calculates its execution order based on
        the `order` class attribute.
        '''
        cls._registry[cls.name] = cls

        for index, item in enumerate((*cls.order[0], *cls.order[1])):
            before = index < len(cls.order[0])
            if isinstance(item, str):
                # eg: 'fenced-code-blocks', which may not be there
                item = cls._registry.get(item)
                if item is None:
                    continue
            if not isinstance(item, Stage) and issubclass(item, Extra):
                # eg: FencedCodeBlocks
                cls._place_next_to(item, before)
            else:
                # eg: Stage.PREPROCESS
                cls._place_at_stage(item, before)

    @classmethod
    def _place_next_to(cls, other: type['Extra'], before: bool):
        for exec_orders in Extra._exec_order.values():
            # insert this extra everywhere the other one is mentioned
            for section in exec_orders:
                if other in section:
                    to_index = section.index(other)
                    if not before:
                        to_index += 1
                    section.insert(to_index, cls)

    @classmethod
    def _place_at_stage(cls, stage: Stage, before: bool):
        Extra._exec_order.setdefault(stage, ([], []))
        if cls in Extra._exec_order[stage][0 if before else 1]:
            # extra is already runnig after this stage. Don't duplicate that effort
            return
        if before:
            Extra._exec_order[stage][0].insert(0, cls)
        else:
            Extra._exec_order[stage][1].append(cls)

    @abstractmethod
    def run(self, text: str) -> str:
        '''
        Run the extra against the given text.

        Returns:
            The new text after being modified by the extra
        '''
        ...

    def test(self, text: str) -> bool:
        '''
        Check a section of markdown to see if this extra should be run upon it.
        The default implementation will always return True but it's recommended to override
        this behaviour to improve performance.
        '''
        return True
