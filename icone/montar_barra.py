"""Gera o ícone "parado" da barra de menus (sem as linhas de movimento) a partir da silhueta 1024 do pacote de arte.

O ícone "mexendo" (com as linhas) vem pronto do pacote: barra/mexendo.png e barra/mexendo@2x.png.
Uso: <python do venv> icone/montar_barra.py
"""
from pathlib import Path

from AppKit import (NSBitmapImageRep, NSCompositingOperationClear, NSGraphicsContext,
                    NSImage, NSPNGFileType, NSRectFillUsingOperation, NSMakeRect)

AQUI = Path(__file__).parent
FONTE = AQUI / "fonte" / "barra_preto_1024.png"
CORTE_X = 350  # tudo à esquerda disto (em px do 1024) são as linhas de movimento


def gerar(lado, destino):
    origem = NSImage.alloc().initWithContentsOfFile_(str(FONTE))
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, lado, lado, 8, 4, True, False, "NSDeviceRGBColorSpace", 0, 0)
    ctx = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(ctx)
    ctx.setImageInterpolation_(3)  # alta qualidade
    origem.drawInRect_(NSMakeRect(0, 0, lado, lado))
    NSRectFillUsingOperation(NSMakeRect(0, 0, lado * CORTE_X / 1024, lado), NSCompositingOperationClear)
    NSGraphicsContext.restoreGraphicsState()
    rep.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(str(destino), True)


if __name__ == "__main__":
    (AQUI / "barra").mkdir(exist_ok=True)
    gerar(18, AQUI / "barra" / "parado.png")
    gerar(36, AQUI / "barra" / "parado@2x.png")
    print("ok: barra/parado.png e barra/parado@2x.png")
