from click_cadquery import define_app

from . import lid as _lid
from .main import Param, build

main = define_app(Param, build)
lid = define_app(_lid.LidParam, _lid.build)
