"""Tests for input handler in mock mode."""

import os
os.environ["MOCK_GPIO"] = "1"

import pytest
import pygame

from src.input import InputHandler, InputEvent

pygame.init()
pygame.display.set_mode((1, 1))


@pytest.fixture
def inp():
    config = {"hardware": {"mock_gpio": True}, "power": {"shutdown_hold_seconds": 3}}
    return InputHandler(config)


def make_keydown(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0, "scancode": 0, "unicode": ""})


def test_tab_switch_fires(inp):
    received = []
    inp.on(InputEvent.TAB_SWITCH, lambda e: received.append(e.data))

    inp.process_pygame_event(make_keydown(pygame.K_1))
    inp.process_pygame_event(make_keydown(pygame.K_3))
    inp.process_pygame_event(make_keydown(pygame.K_5))

    assert received == [0, 2, 4]


def test_encoder_up_down(inp):
    events = []
    inp.on(InputEvent.ENCODER_UP,   lambda e: events.append("up"))
    inp.on(InputEvent.ENCODER_DOWN, lambda e: events.append("down"))

    inp.process_pygame_event(make_keydown(pygame.K_UP))
    inp.process_pygame_event(make_keydown(pygame.K_DOWN))
    inp.process_pygame_event(make_keydown(pygame.K_UP))

    assert events == ["up", "down", "up"]


def test_encoder_push(inp):
    pushed = []
    inp.on(InputEvent.ENCODER_PUSH, lambda e: pushed.append(True))
    inp.process_pygame_event(make_keydown(pygame.K_RETURN))
    assert pushed == [True]


def test_torch_toggle(inp):
    toggled = []
    inp.on(InputEvent.TORCH_TOGGLE, lambda e: toggled.append(True))
    inp.process_pygame_event(make_keydown(pygame.K_t))
    assert toggled == [True]


def test_touch_event(inp):
    touches = []
    inp.on(InputEvent.TOUCH, lambda e: touches.append(e.data))
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (100, 200), "button": 1})
    inp.process_pygame_event(event)
    assert touches == [(100, 200)]


def test_multiple_callbacks(inp):
    calls = []
    inp.on(InputEvent.TAB_SWITCH, lambda e: calls.append(f"A{e.data}"))
    inp.on(InputEvent.TAB_SWITCH, lambda e: calls.append(f"B{e.data}"))
    inp.process_pygame_event(make_keydown(pygame.K_2))
    assert "A1" in calls and "B1" in calls
