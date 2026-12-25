#!/usr/bin/env python3
"""Open the ODT in LibreOffice via UNO, update TOC indexes, save ODT and PDF."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

import uno
from com.sun.star.beans import PropertyValue


def pv(name, value):
    p = PropertyValue()
    p.Name = name
    p.Value = value
    return p


def url(path):
    return "file://" + urllib.parse.quote(os.path.abspath(path))


def main(odt_path, pdf_path):
    odt_path = os.path.abspath(odt_path)
    pdf_path = os.path.abspath(pdf_path)
    profile = tempfile.mkdtemp(prefix="lo_profile_")
    port = 2083
    proc = subprocess.Popen([
        "soffice", "--headless", "--invisible", "--norestore", "--nologo",
        "--nodefault", "--nofirststartwizard",
        "-env:UserInstallation=file://" + profile,
        "--accept=socket,host=127.0.0.1,port=%d;urp;StarOffice.ComponentContext" % port,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext(
            "com.sun.star.bridge.UnoUrlResolver", local)
        ctx = None
        for attempt in range(60):
            try:
                ctx = resolver.resolve(
                    "uno:socket,host=127.0.0.1,port=%d;urp;StarOffice.ComponentContext" % port)
                break
            except Exception:
                time.sleep(0.5)
        if ctx is None:
            raise RuntimeError("could not connect to LibreOffice")

        smgr = ctx.ServiceManager
        desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        doc = desktop.loadComponentFromURL(
            url(odt_path), "_blank", 0, (pv("Hidden", True),))

        # Recalculate indexes twice: the first pass fills the TOC, the second
        # fixes page numbers after layout has changed.
        for _ in range(2):
            try:
                doc.refresh()
            except Exception:
                pass
            indexes = doc.getDocumentIndexes()
            for i in range(indexes.getCount()):
                indexes.getByIndex(i).update()
            try:
                doc.getTextFields().refresh()
            except Exception:
                pass
            try:
                doc.refresh()
            except Exception:
                pass
            time.sleep(0.2)

        # Save the updated ODT.
        doc.storeToURL(url(odt_path), (
            pv("FilterName", "writer8"),
            pv("Overwrite", True),
        ))
        # Export PDF.
        doc.storeToURL(url(pdf_path), (
            pv("FilterName", "writer_pdf_Export"),
            pv("Overwrite", True),
        ))
        doc.close(True)
        print("updated:", odt_path)
        print("exported:", pdf_path)
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
