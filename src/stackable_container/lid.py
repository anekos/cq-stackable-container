from typing import Literal, Self

import cadquery as cq
from click_cadquery import BuildParam
from click_cadquery.git import version_number as ver
from pydantic import Field, model_validator

from .main import (
    BOTTOM_RADIUS_RATIO,
    CLEARANCE_RATIO,
    CORNER_RADIUS_RATIO,
    outer_shape,
    step_range,
)


class LidParam(BuildParam):
    kind: Literal["cover", "inset"] = Field(
        default="cover",
        description="cover: fits over the outside of the rim; "
        "inset: drops into the opening like a stacked container",
    )
    # Must match the container the lid goes on.
    width: int = 120
    depth: int = 120
    thickness: float = 2.0
    skirt: float = Field(
        default=10.0,
        gt=0,
        description="How far the cover reaches down the outside wall (cover only)",
    )
    # Spiral vase mode: the slicer lays the plate as bottom layers and the
    # skirt as one perimeter, so the body is left solid and upside down.
    vase: bool = Field(
        default=False,
        description="Solid, upside-down body for spiral vase mode (cover only)",
    )
    vase_wall: float = Field(
        default=0.45,
        gt=0,
        description="Line width the slicer will print the vase wall with",
    )

    @model_validator(mode="after")
    def _vase_only_for_cover(self) -> Self:
        if self.vase and self.kind != "cover":
            raise ValueError("vase mode is only available for the cover lid")
        return self

    @property
    def filename(self) -> str:
        name = f"v{ver()}-lid-{self.kind}-{self.width}w{self.depth}d{self.thickness}t"
        if self.kind == "cover":
            name += f"{self.skirt}s"
        if self.vase:
            name += f"-vase{self.vase_wall}w"
        return f"{name}.stl"


def _cover(param: LidParam) -> cq.Workplane:
    """A cap that sits on the rim and wraps around the outside of the wall.

    The inside is the container's outline grown by the clearance, so the skirt
    slides over the body with ``clearance`` of play; the plate rests on the
    rim. Corner radii grow by the same amount, keeping the gap even all round.

    In vase mode the slicer draws the wall just inside the outline, one line
    wide, so the outline grows by the line width instead of ``thickness`` to
    keep the same inner fit. The body is left solid and placed upside down,
    plate on the bed, with the fillet on the bed side.
    """
    t = param.thickness
    wall = param.vase_wall if param.vase else t
    grow = t * CLEARANCE_RATIO + wall
    corner = t * CORNER_RADIUS_RATIO + grow

    outer = (
        cq.Workplane("XY")
        .placeSketch(
            cq.Sketch()
            .rect(param.width + 2 * grow, param.depth + 2 * grow)
            .vertices()
            .fillet(corner)
        )
        .extrude(param.skirt + t)
    )
    if param.vase:
        return outer.faces("<Z").edges().fillet(t * BOTTOM_RADIUS_RATIO)
    outer = outer.faces(">Z").edges().fillet(t * BOTTOM_RADIUS_RATIO)
    return outer.faces("<Z").shell(-t)


def _inset(param: LidParam) -> cq.Workplane:
    """The bottom of a container turned into a hollow skirt.

    The same foot and S-shaped step drop into the opening, and the body above
    the step is closed by a plate of one wall thickness. It therefore seats on
    the rim exactly like a stacked container, and clears dividers the same way.

    Above the step there is a straight band of one wall thickness before the
    plate: without it the inner face of the plate would land exactly on the
    seam between the step and the body, and the shell fails.
    """
    t = param.thickness
    _, step_top = step_range(t)

    outer = outer_shape(param.width, param.depth, t, step_top + 2 * t)
    outer = outer.faces(">Z").edges().fillet(t * BOTTOM_RADIUS_RATIO)
    return outer.faces("<Z").shell(-t)


def build(param: LidParam) -> cq.Workplane:
    match param.kind:
        case "cover":
            return _cover(param)
        case "inset":
            return _inset(param)
