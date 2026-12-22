"""
Minecraft Example:
[Note]: Fictious API for the example.

Host: api.minecraft.com
Endpoints:
- All Servers: {host}/servers
- Specific Servier: 
- Servers: servers/{server_id}
- Server Players: servers/{server_id}/players
- Accounts: accounts/{account_id}
- Player Inventories
- Account Settings
"""
from endpoint import Client, Namespace, Resource


class Users(Resource):
    
    


class Roles(Resource):
    ...


class Admin(Namespace):
    path_prefix = "/admin"

    users = Users()
    roles = Roles()


class Billing(Namespace):
    path_prefix = "/billing"

    invoices = Invoices()
    subscriptions = Subscriptions()


class ExampleAPI(Client):
    base_url = "https://api.example.com"

    admin = Admin()
    billing = Billing()