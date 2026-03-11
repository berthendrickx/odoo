"""
Rename octopus_* / mail_forward_* columns and config parameters to itconfig_mail_forward_*.
"""
import logging
_logger = logging.getLogger(__name__)


def migrate(cr, version):
    # Rename DB columns on account_move (handles both old octopus_ and mail_forward_ origins)
    for old, new in [
        ('octopus_forward_state',  'itconfig_mail_forward_state'),
        ('octopus_forward_date',   'itconfig_mail_forward_date'),
        ('mail_forward_state',     'itconfig_mail_forward_state'),
        ('mail_forward_date',      'itconfig_mail_forward_date'),
    ]:
        cr.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'account_move' AND column_name = %s
        """, (old,))
        if cr.fetchone():
            cr.execute('ALTER TABLE account_move RENAME COLUMN "%s" TO "%s"' % (old, new))
            _logger.info('Renamed account_move.%s -> %s', old, new)

    # Rename ir.config_parameter keys (handles both old prefixes)
    param_renames = {
        'octopus_forward.destination_name':       'itconfig_mail_forward.destination_name',
        'octopus_forward.import_email_incoming':  'itconfig_mail_forward.import_email_incoming',
        'octopus_forward.import_email_outgoing':  'itconfig_mail_forward.import_email_outgoing',
        'mail_forward.destination_name':          'itconfig_mail_forward.destination_name',
        'mail_forward.import_email_incoming':     'itconfig_mail_forward.import_email_incoming',
        'mail_forward.import_email_outgoing':     'itconfig_mail_forward.import_email_outgoing',
    }
    for old_key, new_key in param_renames.items():
        cr.execute("""
            UPDATE ir_config_parameter SET key = %s WHERE key = %s
        """, (new_key, old_key))
        if cr.rowcount:
            _logger.info('Renamed config param %s -> %s', old_key, new_key)
