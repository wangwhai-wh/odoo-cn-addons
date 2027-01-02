# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.tools.translate import get_po_paths, translation_file_reader


class TestZhCNTranslation(TransactionCase):
    def test_zh_cn_po_is_readable_by_odoo20(self):
        """The webclient translation aggregator must parse every PO entry."""
        paths = list(get_po_paths("cn_social_crm", "zh_CN"))
        self.assertTrue(paths, "zh_CN translation file should exist")

        rows = []
        for path in paths:
            rows.extend(translation_file_reader(path, fileformat="po"))

        self.assertTrue(rows, "zh_CN PO should contain model/code translations")
        translated = {}
        for row in rows:
            source = row.get("src")
            value = row.get("value")
            if source and value:
                translated.setdefault(source, value)

        self.assertEqual(translated.get("Platform"), "平台")
        self.assertEqual(translated.get("Inbound Messages"), "社交消息记录")
        self.assertEqual(
            translated.get("Automatically create CRM leads"),
            "自动创建 CRM 线索",
        )
