from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    itconfig_mail_forward_destination_name = fields.Char(
        string='Accountant Software Name',
        help='Display name used in the UI, emails and chatter (e.g. "Octopus" or "BilltoBox").',
        config_parameter='itconfig_mail_forward.destination_name',
    )
    itconfig_mail_forward_email_incoming = fields.Char(
        string='Octopus Email – Incoming Invoices',
        help='Octopus import address for vendor bills received via Peppol '
             '(e.g. uid-008352-24-PI@import.octopus.be).',
        config_parameter='itconfig_mail_forward.import_email_incoming',
    )
    itconfig_mail_forward_email_outgoing = fields.Char(
        string='Octopus Email – Outgoing Invoices',
        help='Octopus import address for customer invoices sent to customers '
             '(e.g. uid-008352-24-SI@import.octopus.be).',
        config_parameter='itconfig_mail_forward.import_email_outgoing',
    )
