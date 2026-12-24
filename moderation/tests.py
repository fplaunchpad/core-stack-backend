from unittest.mock import MagicMock, patch

from django.test import TestCase

from moderation.utils.update_csdb import sync_form_type


class SyncFormTypeTest(TestCase):

    def test_returns_false_for_unknown_resource_type(self):
        result = sync_form_type("unknown_type")
        self.assertFalse(result)

    @patch("moderation.utils.update_csdb.get_edited_updated_all_submissions")
    @patch("moderation.utils.update_csdb.get_dynamic_filter_query", return_value="$filter=...")
    def test_returns_true_and_calls_resync_on_success(self, mock_filter, mock_client_cls):
        mock_client = MagicMock()
        mock_client.get_edited_updated_submissions.return_value = []
        mock_client_cls.return_value = mock_client

        # sync_form_type reads the resync function from _FORM_SYNC_CONFIG, which
        # is built at import, so patch the entry rather than the module name.
        mock_resync = MagicMock()
        with patch.dict(
            "moderation.utils.update_csdb._FORM_SYNC_CONFIG",
            {"settlement": ("Settlement Form", mock_resync)},
        ):
            result = sync_form_type("settlement")

        self.assertTrue(result)
        mock_resync.assert_called_once_with([])

    @patch("moderation.utils.update_csdb.get_edited_updated_all_submissions")
    @patch("moderation.utils.update_csdb.get_dynamic_filter_query", return_value="$filter=...")
    def test_passes_correct_form_id_for_each_type(self, mock_filter, mock_client_cls):
        mock_client = MagicMock()
        mock_client.get_edited_updated_submissions.return_value = []
        mock_client_cls.return_value = mock_client

        from moderation.utils.update_csdb import _FORM_SYNC_CONFIG
        from moderation.utils.form_mapping import corestack

        forms = {
            "settlement": "Settlement Form",
            "well": "Well Form",
            "waterbody": "water body form",
            "cropping": "cropping pattern form",
            "plan_gw": "new recharge structure form",
            "plan_agri": "new irrigation form",
            "livelihood": "livelihood form",
            "main_swb": "propose maintenance on water structure form",
            "main_gw": "propose maintenance on existing water recharge form",
            "main_swb_rs": "propose maintenance of remotely sensed water structure form",
            "main_agri": "propose maintenance on existing irrigation form",
            "agrohorticulture": "Agrohorticulture",
        }
        self.assertEqual(set(_FORM_SYNC_CONFIG), set(forms))

        for resource_type, form_key in forms.items():
            mock_client.get_edited_updated_submissions.reset_mock()
            sync_form_type(resource_type)
            call_kwargs = mock_client.get_edited_updated_submissions.call_args[1]
            self.assertEqual(
                call_kwargs["form_id"],
                corestack[form_key],
                msg=f"Wrong form_id for resource_type='{resource_type}'",
            )

    @patch("moderation.utils.update_csdb.get_edited_updated_all_submissions")
    @patch("moderation.utils.update_csdb.get_dynamic_filter_query", return_value="$filter=...")
    def test_returns_false_and_does_not_raise_on_odk_error(self, mock_filter, mock_client_cls):
        mock_client_cls.side_effect = Exception("ODK connection refused")

        result = sync_form_type("settlement")

        self.assertFalse(result)

    @patch("moderation.utils.update_csdb.get_edited_updated_all_submissions")
    @patch("moderation.utils.update_csdb.get_dynamic_filter_query", return_value="$filter=...")
    def test_does_not_update_sync_metadata(self, mock_filter, mock_client_cls):
        mock_client = MagicMock()
        mock_client.get_edited_updated_submissions.return_value = []
        mock_client_cls.return_value = mock_client

        row = MagicMock()
        with patch("moderation.models.SyncMetadata.objects") as mock_meta:
            mock_meta.get_or_create.return_value = (row, False)
            self.assertTrue(sync_form_type("settlement"))
            row.update_last_synced.assert_not_called()
            row.save.assert_not_called()
            mock_meta.update.assert_not_called()
            mock_meta.filter.assert_not_called()
