import logging
import traceback

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'

    itconfig_mail_forward_state = fields.Selection(
        selection=[
            ('pending', 'Pending'),
            ('sent', 'Sent'),
            ('error', 'Error'),
        ],
        string='Accountant Forward Status',
        copy=False,
        index=True,
    )
    itconfig_mail_forward_date = fields.Datetime(
        string='Forwarded to Accountant on',
        copy=False,
        readonly=True,
    )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_destination_name(self):
        """Return the configured destination name, defaulting to 'Octopus'."""
        return (
            self.env['ir.config_parameter'].sudo().get_param(
                'itconfig_mail_forward.destination_name'
            ) or 'Octopus'
        )

    def _get_forward_email(self):
        self.ensure_one()
        param = self.env['ir.config_parameter'].sudo()
        if self.move_type in ('in_invoice', 'in_refund'):
            return param.get_param('itconfig_mail_forward.import_email_incoming') or None
        else:
            return param.get_param('itconfig_mail_forward.import_email_outgoing') or None

    def _partner_has_vat(self):
        self.ensure_one()
        return bool(self.partner_id.commercial_partner_id.vat)

    def _get_or_generate_ubl_attachment(self):
        """Return existing or freshly generated UBL BIS3 attachment, or None."""
        self.ensure_one()
        self.invalidate_recordset(fnames=['ubl_cii_xml_id', 'ubl_cii_xml_file'])
        if self.ubl_cii_xml_id:
            return self.ubl_cii_xml_id
        try:
            builder = self.env['account.edi.xml.ubl_bis3']
            xml_content, errors = builder._export_invoice(self)
            if errors:
                _logger.warning('UBL generation warnings for %s: %s', self.name, errors)
            if xml_content:
                filename = builder._export_invoice_filename(self)
                return self.env['ir.attachment'].create({
                    'name': filename,
                    'raw': xml_content,
                    'mimetype': 'application/xml',
                    'res_model': self._name,
                    'res_id': self.id,
                })
        except Exception as e:
            _logger.error('Failed to generate UBL on the fly for %s: %s', self.name, e)
        return None

    def _get_pdf_attachment(self):
        """Return the PDF attachment, invalidating cache first."""
        self.ensure_one()
        self.invalidate_recordset(fnames=['invoice_pdf_report_id', 'invoice_pdf_report_file'])
        if self.invoice_pdf_report_id:
            return self.invoice_pdf_report_id
        return self.env['ir.attachment'].search([
            ('res_model', '=', 'account.move'),
            ('res_id', '=', self.id),
            ('mimetype', '=', 'application/pdf'),
        ], limit=1) or None

    def _get_incoming_ubl_attachment(self):
        """Return the UBL XML attachment stored on an incoming Peppol bill."""
        self.ensure_one()
        attachment = self.env['ir.attachment'].search([
            ('res_model', '=', 'account.move'),
            ('res_id', '=', self.id),
            ('mimetype', 'in', ['application/xml', 'text/xml']),
        ], limit=1)
        if not attachment:
            attachment = self.env['ir.attachment'].search([
                ('res_model', '=', 'account.move'),
                ('res_id', '=', self.id),
                ('name', 'ilike', '.xml'),
            ], limit=1)
        return attachment or None

    # ------------------------------------------------------------------
    # Core forward logic
    # ------------------------------------------------------------------

    def action_forward_to_accountant(self):
        self.ensure_one()
        dest = self._get_destination_name()
        forward_email = self._get_forward_email()
        if not forward_email:
            direction = _('incoming') if self.move_type in ('in_invoice', 'in_refund') else _('outgoing')
            raise UserError(_(
                'No %s import email configured for %s invoices. '
                'Please set it in Accounting → Configuration → Settings.'
            ) % (dest, direction))

        attachment = None
        is_pdf = False

        if self.move_type in ('out_invoice', 'out_refund'):
            if self._partner_has_vat():
                attachment = self._get_or_generate_ubl_attachment()
            if not attachment:
                attachment = self._get_pdf_attachment()
                is_pdf = True
        else:
            attachment = self._get_incoming_ubl_attachment()
            if not attachment:
                attachment = self._get_pdf_attachment()
                is_pdf = True

        if not attachment:
            msg = _('No document (UBL or PDF) found for this invoice. Cannot forward to %s.') % dest
            self._log_forward_error(msg)
            return False

        try:
            self._send_forward_email(forward_email, attachment, is_pdf=is_pdf)
            self._mark_sent(is_pdf=is_pdf)
        except Exception as e:
            err_detail = traceback.format_exc()
            _logger.error('Forward to %s failed for move %s: %s\n%s', dest, self.name, e, err_detail)
            self._log_forward_error(str(e))
            return False

        return True

    def _send_forward_email(self, forward_email, attachment, is_pdf=False):
        self.ensure_one()
        dest = self._get_destination_name()
        doc_type = _('PDF') if is_pdf else _('UBL XML')
        mail = self.env['mail.mail'].sudo().create({
            'subject': _('Invoice %s - %s for %s') % (self.name, doc_type, dest),
            'email_to': forward_email,
            'body_html': _(
                '<p>Please find attached the invoice <strong>%s</strong> (%s).</p>'
            ) % (self.name, doc_type),
            'attachment_ids': [(4, attachment.id)],
        })
        mail.send()

    def _mark_sent(self, is_pdf=False):
        self.ensure_one()
        dest = self._get_destination_name()
        now = fields.Datetime.now()
        self.write({
            'itconfig_mail_forward_state': 'sent',
            'itconfig_mail_forward_date': now,
        })
        doc_type = _('PDF — B2C customer') if is_pdf else _('UBL XML')
        self.message_post(
            body=_('✅ Invoice forwarded to %s on %s (%s).') % (
                dest, fields.Datetime.to_string(now), doc_type
            ),
            message_type='comment',
            subtype_xmlid='mail.mt_note',
        )

    def _log_forward_error(self, error_msg):
        self.ensure_one()
        dest = self._get_destination_name()
        self.write({'itconfig_mail_forward_state': 'error'})
        self.message_post(
            body=_('❌ Failed to forward to %s: %s') % (dest, error_msg),
            message_type='comment',
            subtype_xmlid='mail.mt_note',
        )

    # ------------------------------------------------------------------
    # Automatic triggers
    # ------------------------------------------------------------------

    def action_post(self):
        res = super().action_post()
        vendor_bills = self.filtered(
            lambda m: m.move_type in ('in_invoice', 'in_refund')
                      and m.itconfig_mail_forward_state not in ('sent',)
        )
        for bill in vendor_bills:
            if bill._get_forward_email():
                try:
                    bill.action_forward_to_accountant()
                except Exception as e:
                    _logger.error('Auto-forward failed for bill %s: %s', bill.name, e)
        return res

    def action_bulk_forward_to_accountant(self):
        """Server action: forward selected invoices, show summary notification."""
        dest = self._get_destination_name()
        sent, skipped, failed = [], [], []
        for inv in self:
            if inv.itconfig_mail_forward_state == 'sent':
                skipped.append(inv.name)
                continue
            if not inv._get_forward_email():
                failed.append('%s (no %s email configured)' % (inv.name, dest))
                continue
            success = inv.action_forward_to_accountant()
            if success:
                sent.append(inv.name)
            else:
                failed.append(inv.name)

        lines = []
        if sent:
            lines.append('✅ Forwarded (%d): %s' % (len(sent), ', '.join(sent)))
        if skipped:
            lines.append('⏭ Already sent (%d): %s' % (len(skipped), ', '.join(skipped)))
        if failed:
            lines.append('❌ Failed (%d): %s' % (len(failed), ', '.join(failed)))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Forward to %s') % dest,
                'message': '\n'.join(lines) or _('Nothing to do.'),
                'type': 'success' if not failed else 'warning',
                'sticky': True,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
