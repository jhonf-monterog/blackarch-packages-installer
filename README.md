# blackarch-packages-installer

The software of [blackarch-bootstrap](https://github.com/jhonf-monterog/blackarch-bootstrap), which installs and
updates it. The packages are listed in `packages.conf`.

Under the [MIT license](LICENSE), except `opt/apps/.lib/files/morxcrack`, which has the one of Perl.

## Tools by type

The 5,481 tools of the menu, and the 64 that were removed. Each type has a page with the name,
the version, the description and the state of its tools. A tool with several types is in each of them,
as in the menu.

- ✅ **Installed**: it is in the menu, and it is installed the first time it is opened.
- ❌ **Removed**: it is not in the menu, because it does not open. If another tool of the menu does the
  same, it says which one.

|Type|✅ Installed|❌ Removed|
|---|--:|--:|
|[ai](tools/ai.md)|13||
|[anti-forensic](tools/anti-forensic.md)|13|1|
|[automation](tools/automation.md)|229|4|
|[automobile](tools/automobile.md)|39|1|
|[backdoor](tools/backdoor.md)|108||
|[binary](tools/binary.md)|293|2|
|[bluetooth](tools/bluetooth.md)|58|1|
|[code-audit](tools/code-audit.md)|75|1|
|[cracker](tools/cracker.md)|572|4|
|[crypto](tools/crypto.md)|184|4|
|[database](tools/database.md)|7||
|[debugger](tools/debugger.md)|92|1|
|[decompiler](tools/decompiler.md)|68||
|[defensive](tools/defensive.md)|217|1|
|[disassembler](tools/disassembler.md)|95|1|
|[dos](tools/dos.md)|213||
|[drone](tools/drone.md)|6||
|[exploitation](tools/exploitation.md)|547|8|
|[fingerprint](tools/fingerprint.md)|91|1|
|[firmware](tools/firmware.md)|5||
|[forensic](tools/forensic.md)|420|4|
|[fuzzer](tools/fuzzer.md)|357|9|
|[gpu](tools/gpu.md)|1||
|[hardware](tools/hardware.md)|34||
|[honeypot](tools/honeypot.md)|26|2|
|[ids](tools/ids.md)|12||
|[keylogger](tools/keylogger.md)|4|2|
|[malware](tools/malware.md)|88||
|[misc](tools/misc.md)|521|5|
|[mobile](tools/mobile.md)|99|1|
|[networking](tools/networking.md)|994|5|
|[nfc](tools/nfc.md)|4||
|[packer](tools/packer.md)|10||
|[proxy](tools/proxy.md)|97|1|
|[radio](tools/radio.md)|123|3|
|[recon](tools/recon.md)|781|10|
|[reversing](tools/reversing.md)|272|1|
|[scanner](tools/scanner.md)|1,144|12|
|[sniffer](tools/sniffer.md)|310|5|
|[social](tools/social.md)|114|4|
|[spoof](tools/spoof.md)|220||
|[stego](tools/stego.md)|20||
|[threat-model](tools/threat-model.md)|1||
|[tunnel](tools/tunnel.md)|53|1|
|[unpacker](tools/unpacker.md)|7||
|[voip](tools/voip.md)|35|1|
|[webapp](tools/webapp.md)|518|9|
|[windows](tools/windows.md)|256||
|[wireless](tools/wireless.md)|299|8|
|[wordlist](tools/wordlist.md)|5||

They come from the packages of [blackarch.org/tools](https://blackarch.org/tools), and a package may bring
several. The versions are the ones in the repositories on 2027-01-02. `scripts/catalog` writes this list.

The other 23 packages of BlackArch have nothing to open, because they are drivers, libraries,
plugins, documentation or groups of packages: android-udev-rules, batman-adv, bettercap-ui, cpptest, crackmapexec-pingcastle, distorm, gr-dect2, ivre-docs, ivre-web, libtins, lief, lorcon, metasploit-autopwn, netexec-pingcastle, openvas, peda, pyinstaller-hooks-contrib, radare2-keystone, radare2-unicorn, rtl8814au-dkms-git, tyton, vulscan, yate-bts.
