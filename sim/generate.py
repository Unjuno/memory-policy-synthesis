"""Generate compile-time integer weights from a separately reviewed candidate."""
import json
from pathlib import Path
from sim.engine import validate_weights
def main():
    p=Path('sim/candidate.json')
    w=validate_weights(json.loads(p.read_text())['weights'])
    Path('build').mkdir(exist_ok=True)
    Path('build/sim_weights.h').write_text(
        '/* generated; do not edit */\n#define MPS_WEIGHTS {'+', '.join(map(str,w))+'}\n')
if __name__=='__main__':
    main()
