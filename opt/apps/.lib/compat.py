"""compat.py - what Python removed since 3.8 and some BlackArch tools still use.

fixes.sh puts it in the environments of those tools (old_python), and Python loads it
when it starts. It only adds what is missing: it does not change what Python has.
"""
import ast
import asyncio
import collections
import collections.abc
import configparser
import html
import html.parser
import importlib.machinery
import inspect
import locale
import logging
import pkgutil
import plistlib
import ssl
import sys
import threading
import time
import types
import unittest
import xml.etree.ElementTree


def read_plist(path):
    with open(path, "rb") as f:
        return plistlib.load(f)


def add(module, name, value):
    if not hasattr(module, name):
        setattr(module, name, value)


for name in collections.abc.__all__:
    add(collections, name, getattr(collections.abc, name))

add(asyncio, "coroutine", types.coroutine)
add(asyncio, "get_child_watcher", lambda: None)
add(inspect, "getargspec", lambda function: inspect.getfullargspec(function)[:4])
add(html.parser.HTMLParser, "unescape", lambda self, text: html.unescape(text))
add(threading.Thread, "isAlive", threading.Thread.is_alive)
add(time, "clock", time.perf_counter)
add(configparser, "SafeConfigParser", configparser.ConfigParser)
add(configparser.RawConfigParser, "readfp", lambda self, file, name=None: self.read_file(file, name))
add(plistlib, "readPlist", read_plist)
add(plistlib, "readPlistFromBytes", plistlib.loads)
add(logging, "warn", logging.warning)
add(locale, "format",
    lambda text, value, grouping=False, monetary=False: locale.format_string(text, value, grouping, monetary))
add(unittest, "makeSuite", lambda case, prefix="test": unittest.defaultTestLoader.loadTestsFromTestCase(case))
sys.modules.setdefault("xml.etree.cElementTree", xml.etree.ElementTree)
for name in ("Num", "Str", "Bytes", "NameConstant", "Ellipsis"):
    add(ast, name, ast.Constant)


# until Python 3.14, the main thread had an event loop without creating it
asyncio.set_event_loop(asyncio.new_event_loop())


def wrap_socket(sock, keyfile=None, certfile=None, server_side=False, cert_reqs=ssl.CERT_NONE, ssl_version=None,
                ca_certs=None, do_handshake_on_connect=True, suppress_ragged_eofs=True, ciphers=None):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server_side else ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = cert_reqs
    if ca_certs:
        context.load_verify_locations(ca_certs)
    if certfile:
        context.load_cert_chain(certfile, keyfile)
    if ciphers:
        context.set_ciphers(ciphers)
    return context.wrap_socket(sock, server_side=server_side, do_handshake_on_connect=do_handshake_on_connect,
                               suppress_ragged_eofs=suppress_ragged_eofs)


add(ssl, "wrap_socket", wrap_socket)


def find_loader(name):
    spec = __import__("importlib.util").util.find_spec(name)
    return spec.loader if spec else None


def find_module(finder, name, path=None):
    spec = finder.find_spec(name)
    return spec.loader if spec else None


add(importlib.machinery.FileFinder, "find_module", find_module)
add(pkgutil, "find_loader", find_loader)
add(pkgutil, "get_loader", find_loader)
add(pkgutil, "ImpImporter", type("ImpImporter", (), {}))
