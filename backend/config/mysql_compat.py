"""Compatibility shim allowing PyMySQL to act as MySQLdb for Django 5.2+."""

from __future__ import annotations


def init_pymysql() -> None:
    """Install PyMySQL as MySQLdb with version metadata expected by Django."""
    import pymysql

    if getattr(pymysql, "version_info", (0,)) < (2, 2, 1):
        pymysql.version_info = (2, 2, 1, "final", 0)
    pymysql.install_as_MySQLdb()
