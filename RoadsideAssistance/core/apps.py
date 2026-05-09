from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        # Enable WAL journal mode for SQLite on every new connection.
        # WAL allows concurrent reads + one writer without "database is locked" errors,
        # which is essential for Django's multi-threaded dev server.
        from django.db.backends.signals import connection_created

        def activate_wal(sender, connection, **kwargs):
            if connection.vendor == 'sqlite':
                try:
                    cursor = connection.cursor()
                    cursor.execute('PRAGMA journal_mode=WAL;')
                except Exception:
                    pass

        connection_created.connect(activate_wal)
