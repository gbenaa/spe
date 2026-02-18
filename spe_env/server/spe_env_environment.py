# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""
Spe Env Environment Implementation.

Minimal SPE v0.1 environment.

This environment preserves the scaffolded HTTP schema (SpeAction.message -> SpeObservation)
but interprets message as a command language and maintains a simple in-memory Product list.

Supported commands:

    help
    list
    create:<title>
    show:<product_id>
    publish:<product_id>

This is intentionally minimal:
- Products are only in memory (per environment instance)
- No persistence, no channels, no dependencies
- Reward is a simple proxy for productive actions
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4
from typing import Dict, List, Optional, Tuple

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import State

from models import SpeAction, SpeObservation


@dataclass
class _Product:
    product_id: str
    title: str
    published: bool = False


class SpeEnvironment(Environment):
    """
    Minimal SPE v0.1 environment.

    Maintains a list of Products in memory and supports a small command set.
    """

    # Enable concurrent WebSocket sessions.
    # When True, multiple WebSocket clients can connect simultaneously if the server
    # is configured to create isolated environment instances per session.
    SUPPORTS_CONCURRENT_SESSIONS: bool = True

    def __init__(self):
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._reset_count = 0

        # = In-memory SPE v0.1 state
        self._products: Dict[str, _Product] = {}
        self._last_event: str = "init"

    def reset(self) -> SpeObservation:
        """
        Reset the environment and clear in-memory state.
        """
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._reset_count += 1

        self._products = {}
        self._last_event = "reset"

        message = "SPE v0.1 ready. Type 'help' for commands."
        return SpeObservation(
            echoed_message=message,
            message_length=0,
            done=False,
            reward=0.0,
            metadata=self._build_metadata(),
        )

    def step(self, action: SpeAction) -> SpeObservation:  # type: ignore[override]
        """
        Execute one command against the in-memory SPE v0.1 state.
        """
        self._state.step_count += 1

        raw = (action.message or "").strip()
        length = len(raw)

        response_text, reward, event = self._handle_command(raw)

        self._last_event = event

        return SpeObservation(
            echoed_message=response_text,
            message_length=length,
            done=False,
            reward=reward,
            metadata=self._build_metadata(original_message=raw),
        )

    def _handle_command(self, raw: str) -> Tuple[str, float, str]:
        """
        Parse and handle a command string.
        Returns: (response_text, reward, event_label)
        """
        if raw == "" or raw.lower() == "help":
            return (self._help_text(), 0.0, "help")

        if raw.lower() == "list":
            return (self._list_products_text(), 0.0, "list")

        if raw.lower().startswith("create:"):
            title = raw[len("create:") :].strip()
            if not title:
                return ("Error: create requires a non-empty title. Example: create:My Product", 0.0, "error")
            product = self._create_product(title)
            return (f"Created product {product.product_id}: {product.title}", 1.0, "create")

        if raw.lower().startswith("show:"):
            pid = raw[len("show:") :].strip()
            if not pid:
                return ("Error: show requires a product id. Example: show:pr_123", 0.0, "error")
            product = self._products.get(pid)
            if product is None:
                return (f"Error: unknown product id '{pid}'", 0.0, "error")
            return (self._show_product_text(product), 0.0, "show")

        if raw.lower().startswith("publish:"):
            pid = raw[len("publish:") :].strip()
            if not pid:
                return ("Error: publish requires a product id. Example: publish:pr_123", 0.0, "error")
            product = self._products.get(pid)
            if product is None:
                return (f"Error: unknown product id '{pid}'", 0.0, "error")
            if product.published:
                return (f"Product {pid} is already published.", 0.0, "publish_noop")
            product.published = True
            return (f"Published product {pid}: {product.title}", 2.0, "publish")

        return ("Error: unknown command. Type 'help' for commands.", 0.0, "error")

    def _create_product(self, title: str) -> _Product:
        pid = f"pr_{uuid4().hex[:8]}"
        product = _Product(product_id=pid, title=title, published=False)
        self._products[pid] = product
        return product

    def _help_text(self) -> str:
        return (
            "SPE v0.1 commands:\n"
            "  help\n"
            "  list\n"
            "  create:<title>\n"
            "  show:<product_id>\n"
            "  publish:<product_id>\n"
        )

    def _list_products_text(self) -> str:
        if not self._products:
            return "No products yet. Create one with: create:<title>"
        lines: List[str] = []
        for pid in sorted(self._products.keys()):
            p = self._products[pid]
            status = "published" if p.published else "draft"
            lines.append(f"{pid} [{status}] {p.title}")
        return "Products:\n" + "\n".join(lines)

    def _show_product_text(self, product: _Product) -> str:
        status = "published" if product.published else "draft"
        return f"Product {product.product_id}\nStatus: {status}\nTitle: {product.title}"

    def _build_metadata(self, original_message: Optional[str] = None) -> dict:
        """
        Build a compact metadata payload to inspect state without changing schema.
        """
        products_summary = []
        for pid in sorted(self._products.keys()):
            p = self._products[pid]
            products_summary.append(
                {"product_id": p.product_id, "title": p.title, "published": p.published}
            )

        md = {
            "episode_id": self._state.episode_id,
            "step": self._state.step_count,
            "reset_count": self._reset_count,
            "last_event": self._last_event,
            "product_count": len(self._products),
            "products": products_summary,
        }
        if original_message is not None:
            md["original_message"] = original_message
        return md

    @property
    def state(self) -> State:
        return self._state
