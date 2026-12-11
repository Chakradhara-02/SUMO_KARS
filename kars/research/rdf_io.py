"""Lossless RDF literal output for research evidence, without graph mutation."""
from rdflib import Literal
from rdflib.plugin import register, Serializer
from rdflib.plugins.serializers.trig import TrigSerializer

from kars.storage import filesystem_path


class ExactTrigSerializer(TrigSerializer):
    """Keep literal lexical forms instead of Turtle's rounded double shorthand.

    RDFLib's ordinary TriG writer requests use_plain=True, which formats
    xsd:double with six fractional scientific digits. Literal.n3() emits the
    existing quoted lexical form and datatype, preserving the original value.
    URI, blank-node, graph and triple handling stay with RDFLib's TriG writer.
    """

    def label(self, node, position):
        if isinstance(node, Literal):
            return node.n3()
        return super().label(node, position)


# A separate format leaves RDFLib's default serializer and planner queries alone.
register("kars-trig-exact", Serializer, __name__, "ExactTrigSerializer")


def serialize_trig(dataset, destination=None):
    """Write standard TriG with exact literal text; never modify the dataset."""
    target = filesystem_path(destination) if destination is not None else None
    return dataset.serialize(destination=target, format="kars-trig-exact")
