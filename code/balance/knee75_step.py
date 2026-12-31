"""Извлечение геометрических характеристик вхождений STEP через Open CASCADE 8."""
import csv
from pathlib import Path
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_Label
from OCP.collections import Sequence_TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.TopLoc import TopLoc_Location
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.IFSelect import IFSelect_RetDone


def solids(tool, label, loc):
    if tool.IsReference_s(label):
        ref = TDF_Label()
        tool.GetReferredShape_s(label, ref)
        yield from solids(tool, ref, loc.Multiplied(tool.GetLocation_s(label)))
    elif tool.IsAssembly_s(label):
        seq = Sequence_TDF_Label()
        tool.GetComponents_s(label, seq)
        for i in range(1, seq.Length()+1):
            yield from solids(tool, seq.Value(i), loc)
    else:
        name = TDataStd_Name()
        if not label.FindAttribute(TDataStd_Name.GetID_s(), name):
            raise ValueError('Деталь без имени')
        ex = TopExp_Explorer(tool.GetShape_s(label).Moved(loc), TopAbs_SOLID)
        while ex.More():
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(ex.Current(), props)
            vol = props.Mass()
            values = (*props.CentreOfMass().Coord(), vol/1000, props.MatrixOfInertia().Value(3,3)/vol)
            yield [name.Get().ToExtString(), *(round(x, 5) for x in values)]
            ex.Next()


if __name__ == '__main__':
    base = Path(__file__).resolve().parent
    doc = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    reader = STEPCAFControl_Reader()
    if reader.ReadFile(str(base.parents[1]/'CAD/Robot.STEP')) != IFSelect_RetDone or not reader.Transfer(doc):
        raise ValueError('Ошибка импорта STEP')
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    roots = Sequence_TDF_Label()
    tool.GetFreeShapes(roots)
    assert roots.Length() == 1
    rows = list(solids(tool, roots.Value(1), TopLoc_Location()))
    assert len(rows) == 98
    with (base/'knee75/step.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow('part x_mm y_mm z_mm volume_cm3 iz_per_mass_mm2'.split())
        out.writerows(rows)
