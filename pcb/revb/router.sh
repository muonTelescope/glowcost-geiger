#!/bin/bash
# Freerouting on chimera's WSL, as a filter: .dsn in, .ses out.   route.sh sends this file along with the board. Its clean-up stage takes minutes and is not needed, so it is off.
D=$(mktemp -d); cat > $D/s.dsn; cd $D; ~/muon3/opt/fr/jre/bin/java -Djava.awt.headless=true -jar ~/muon3/opt/fr/freerouting-2.6.0.jar --gui.enabled=false -de s.dsn -do s.ses -mp 24 -mt 6 --router.optimizer.enabled=false > log.txt 2>&1 < /dev/null
grep "pass #" log.txt | cut -c40-170 | tail -n 1 >&2; cat s.ses
