import logging

from odoo import models

_logger = logging.getLogger(__name__)


class AccountMoveSendWizard(models.TransientModel):
    _inherit = 'account.move.send.wizard'

    def action_send_and_print(self, allow_fallback_pdf=False):
        """Override: after the wizard sends the invoice, forward to Octopus."""
        res = super().action_send_and_print(allow_fallback_pdf=allow_fallback_pdf)
        invoice = self.move_id
        if (
            invoice
            and invoice.move_type in ('out_invoice', 'out_refund')
            and invoice.state == 'posted'
            and invoice.itconfig_mail_forward_state not in ('sent',)
            and invoice._get_forward_email()
        ):
            try:
                invoice.action_forward_to_accountant()
            except Exception as e:
                _logger.error(
                    'Octopus auto-forward failed for invoice %s: %s', invoice.name, e
                )
        return res
