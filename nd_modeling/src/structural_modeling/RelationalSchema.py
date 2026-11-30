from pathlib import Path
from datetime import datetime
from .relational_support.VisualTikzImporter import VisualTikzImporter
from .relational_support.SQLiteAdapter import SQLiteAdapter
from .relational_support.TikzCodec import TikzCodec

class RelationalSchema:
    """Coordinates database adapters, offline editing and TikZ persistence."""
    def __init__(self, adapter_factory=SQLiteAdapter):
        self.factory = adapter_factory
        self.adapter = adapter_factory()
        self.snapshot = self.adapter.snapshot()
        self.baseline = self.snapshot['objects']
        self.operations = []
        self.tikz_path = None
        self.database_path = None
        self.last_backup = None

    def _replace(self, adapter):
        self.adapter.close()
        self.adapter = adapter
        self.snapshot = adapter.snapshot()

    def open_database(self, path):
        adapter = self.factory(path)
        self._replace(adapter)
        self.database_path = Path(path)
        self.baseline = self.snapshot['objects']
        self.operations = []
        self.tikz_path = None

    def open_tikz(self, path):
        data = TikzCodec.load(path)
        adapter = self.factory(ddl=[o['sql'] for o in data['baseline']])
        try:
            snapshot = adapter.apply(data['operations'], expected=data['baseline'])
            if snapshot['objects'] != data['snapshot']['objects']:
                raise ValueError('TikZ metadata is inconsistent with its edit history')
        except Exception:
            adapter.close()
            raise
        self._replace(adapter)
        self.baseline = data['baseline']
        self.operations = data['operations']
        self.tikz_path = Path(path)
        self.database_path = None

    def import_visual_tikz(self,path):
        adapter=VisualTikzImporter.load(path)
        self._replace(adapter)
        self.database_path=None
        self.tikz_path=None
        self.baseline=self.snapshot['objects']
        self.operations=[]

    def _backup_if_needed(self,adapter,path,operations):
        if not any(o['kind'] in {'drop_table','drop_field','change_type'} for o in operations):
            return
        path=Path(path)
        backup=path.with_name(path.name+'.nd-backup-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        adapter.save_new(backup)
        self.last_backup=backup

    def edit(self, operation):
        if self.database_path is not None:
            self._backup_if_needed(self.adapter,self.database_path,[operation])
        self.snapshot = self.adapter.apply([operation], expected=self.snapshot['objects'])
        if self.database_path is None:
            self.operations.append(operation)
        else:
            self.baseline = self.snapshot['objects']
            self.operations = []
        if self.tikz_path:
            self.export_tikz(self.tikz_path)

    def export_tikz(self, path):
        TikzCodec.save(path,self.snapshot,self.baseline,self.operations)
        self.tikz_path = Path(path)

    def apply_to_database(self,path):
        adapter = self.factory(path)
        try:
            if adapter.snapshot()['objects'] != self.baseline:
                raise ValueError('Database schema has changed; reload before applying edits.')
            self._backup_if_needed(adapter,path,self.operations)
            adapter.apply(self.operations, expected=self.baseline)
        except Exception:
            adapter.close()
            raise
        self._replace(adapter)
        self.database_path=Path(path)
        self.baseline=self.snapshot['objects']
        self.operations=[]
        if self.tikz_path:
            self.export_tikz(self.tikz_path)

    def create_database(self,path):
        if self.database_path is not None:
            raise ValueError("Create a new schema-only database from an offline document.")
        self.adapter.save_new(path)
        adapter=self.factory(path)
        self._replace(adapter)
        self.database_path=Path(path)
        self.baseline=self.snapshot['objects']
        self.operations=[]
        if self.tikz_path:
            self.export_tikz(self.tikz_path)

    def close(self):
        self.adapter.close()
