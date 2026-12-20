"""C101. Native 3396 -> 2D9E -> FAB4/10CA0 -> FC63, no game-service stubs."""
import argparse,json
from pathlib import Path
import scenario_campaign_read as core


def generate(game,mutation=None,case_list=None):return core.generate(game,mutation,case_list,writer=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
