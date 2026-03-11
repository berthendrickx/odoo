{
    'name': 'Mail Forward',
    'version': '18.0.2.0.0',
    'summary': 'Forward invoices (UBL/PDF) to accountant software via email — Octopus, BilltoBox, Yuki, ...',
    'description': '''
        Forwards invoices to an accountant software import email address.
        Works with any platform that accepts invoices by email (Octopus, BilltoBox, Yuki, ...).
        - Incoming vendor bills: forwarded automatically when confirmed
        - Outgoing customer invoices: forwarded automatically when sent to customer
        - B2B: UBL XML; B2C (no VAT): PDF fallback
        - Status badge, ribbon and chatter log on every invoice
        - Retry button, bulk list action
        - Configurable destination name per company
    ''',
    'author': 'IT Config',
    'category': 'Accounting/Accounting',
    'depends': ['account', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'data/email_template.xml',
        'data/server_action.xml',
        'views/res_config_settings_views.xml',
        'views/account_move_views.xml',
    ],
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
    'license': 'OPL-1',
    'price': 64.00,
    'currency': 'EUR',
}
