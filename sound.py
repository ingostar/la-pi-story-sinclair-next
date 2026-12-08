"""Arrange an original title theme for the Spectrum Next's AY chip."""
from math import pow

BARS = (
    ((67,9),(70,9),(72,6),(74,12),(75,12)),
    ((74,9),(72,9),(70,6),(67,12),(65,12)),
    ((65,9),(67,9),(70,6),(72,12),(73,12)),
    ((72,12),(69,12),(65,9),(62,9),(64,6)),
    ((67,6),(70,12),(72,6),(77,12),(75,12)),
    ((74,9),(70,9),(69,6),(67,12),(63,12)),
    ((65,9),(68,9),(69,6),(74,12),(72,12)),
    ((70,9),(67,9),(66,6),(67,18),(0,6)),
)
BASSES = ((43,50),(39,46),(41,48),(38,45),
          (43,50),(39,46),(38,45),(43,38))


def period(midi):
    if not midi:
        return 0
    return round(1_773_400/(16*440*pow(2,(midi-69)/12)))


def write_theme(build):
    with (build/"theme.inc").open("w") as out:
        out.write("title_music:\n")
        for notes,basses in zip(BARS,BASSES):
            tick=0
            for note,length in notes:
                while length:
                    part=min(length,12-tick%12)
                    lead=period(note)
                    bass=period(basses[(tick//12)%2])
                    out.write(f"    db {part},{lead&255},{lead>>8},{bass&255},{bass>>8},{int(tick%24==12)}\n")
                    tick+=part
                    length-=part
        out.write("    db 0\n")
