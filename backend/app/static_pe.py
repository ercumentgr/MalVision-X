"""Bounded extraction of PE metadata from bytes."""
import pefile


def inspect(data: bytes) -> dict:
    """Parse PE headers and selected data directories."""
    try:
        pe = pefile.PE(data=data, fast_load=True, max_symbol_exports=512)
        with pe:
            directories = pe.OPTIONAL_HEADER.DATA_DIRECTORY
            pe.parse_data_directories(directories=[0, 1])
            security = directories[4] if len(directories) > 4 else None
            sections = [dict(name=s.Name.rstrip(b'\0').decode("ascii", "replace"),
                             start=s.PointerToRawData, end=min(len(data), s.PointerToRawData+s.SizeOfRawData),
                             rva=s.VirtualAddress, entropy=s.get_entropy(),
                             permissions="".join(letter for flag, letter in
                                                 [(0x40000000,"R"),(0x80000000,"W"),(0x20000000,"X")]
                                                 if s.Characteristics & flag))
                        for s in pe.sections if s.PointerToRawData < len(data) and s.SizeOfRawData]
            overlay = pe.get_overlay_data_start_offset()
            return dict(valid=True, type="DLL" if pe.is_dll() else "EXE",
                        machine=hex(pe.FILE_HEADER.Machine), entry_point=pe.OPTIONAL_HEADER.AddressOfEntryPoint,
                        image_base=pe.OPTIONAL_HEADER.ImageBase, timestamp=pe.FILE_HEADER.TimeDateStamp,
                        header_end=min(len(data), pe.OPTIONAL_HEADER.SizeOfHeaders), sections=sections,
                        overlay_offset=overlay, overlay_bytes=len(data)-overlay if overlay is not None else 0,
                        signature_present=bool(security and security.VirtualAddress > 0 and security.Size >= 8
                                               and security.VirtualAddress+security.Size <= len(data)),
                        signature_verified=None,
                        imports={entry.dll.decode("ascii","replace"):
                                 [symbol.name.decode("ascii","replace") if symbol.name else f"#{symbol.ordinal}"
                                  for symbol in entry.imports[:256]]
                                 for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])[:128]},
                        exports=[symbol.name.decode("ascii","replace") if symbol.name else f"#{symbol.ordinal}"
                                 for symbol in getattr(getattr(pe, "DIRECTORY_ENTRY_EXPORT", None), "symbols", [])])
    except (pefile.PEFormatError, ValueError, OverflowError, IndexError):
        return dict(valid=False, sections=[], header_end=0, message="Geçerli PE başlığı bulunamadı.")
