"""Run only with Apache OpenOffice's bundled Python UNO interpreter."""

import os
import sys
import time

import uno
from com.sun.star.beans import PropertyValue
from com.sun.star.connection import NoConnectException


def prop(name, value):
    return PropertyValue(name, 0, value, 0)


def connect(pipe):
    ctx = uno.getComponentContext()
    resolver = ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", ctx
    )
    for _ in range(60):
        try:
            remote = resolver.resolve(
                "uno:pipe,name=" + pipe + ";urp;StarOffice.ComponentContext"
            )
            return remote.ServiceManager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", remote
            )
        except NoConnectException:
            time.sleep(0.25)
    raise RuntimeError("OpenOffice connection failed")


def read(desktop, path):
    doc = desktop.loadComponentFromURL(
        uno.systemPathToFileUrl(os.path.abspath(path)),
        "_blank",
        0,
        (
            prop("Hidden", True),
            prop("ReadOnly", True),
            prop("MacroExecutionMode", 0),
            prop("UpdateDocMode", 0),
        ),
    )
    if doc is None:
        raise ValueError(path)
    return doc


def convert(desktop, source, folder):
    calc = source.endswith(".xlsx")
    name = os.path.splitext(os.path.basename(source))[0]
    target = os.path.join(folder, name + (".ods" if calc else ".odt"))
    doc = read(desktop, source)
    ranges = {
        "ACI_Review": ("Model checks", "A6:F35"),
        "ACI_Market_Intelligence_20250331": ("Universe_Screener", "A5:V9"),
        "ACI_Quarterly_2025_Q1": ("Quarterly_Review", "A7:F11"),
    }

    def values(document):
        sheet, cells = ranges[name]
        return document.Sheets.getByName(sheet).getCellRangeByName(cells).DataArray

    if calc:
        before = values(doc)
    doc.storeToURL(
        uno.systemPathToFileUrl(os.path.abspath(target)),
        (prop("FilterName", "calc8" if calc else "writer8"), prop("Overwrite", True)),
    )
    doc.close(True)
    doc = read(desktop, target)
    if calc:
        for left, right in zip(before, values(doc)):
            for x, y in zip(left, right):
                if x != y and not (isinstance(x, float) and abs(x - y) < 1e-8):
                    raise ValueError("Conversion changed a cell")
    elif doc.TextTables.Count != 1:
        raise ValueError("Missing Writer table")
    if calc:
        print(
            name,
            doc.Sheets.Count,
            "sheets",
            sum(doc.Sheets.getByIndex(i).Charts.Count for i in range(doc.Sheets.Count)),
            "charts",
        )
        if name != "ACI_Review" and not any(
            doc.Sheets.getByIndex(i).Charts.Count for i in range(doc.Sheets.Count)
        ):
            raise ValueError("Missing chart")
    else:
        print(name, doc.TextTables.Count, "tables")
    doc.close(True)


if __name__ == "__main__":
    app = connect(sys.argv[1])
    try:
        for filename in sys.argv[3:]:
            convert(app, filename, sys.argv[2])
    finally:
        app.terminate()
