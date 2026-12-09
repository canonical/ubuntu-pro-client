from behave import when

from features.steps.files import (
    when_i_create_file_with_content,
    when_i_push_file,
)
from features.steps.shell import when_i_run_command
from features.util import SUT

FAULT_SERVER_OPENSSL_CONFIG = """\
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = localhost
[ext]
subjectAltName = DNS:localhost
basicConstraints = critical,CA:TRUE
"""


@when("I disable access to {website}")
def block_access_to_address(context, website):
    when_i_run_command(
        context,
        "sed -i '1i127.0.0.1 {}' /etc/hosts".format(website),
        "with sudo",
    )


@when("I disable any internet connection on the machine")
@when("I disable any internet connection on the `{machine_name}` machine")
def disable_internet_connection(context, machine_name=SUT):
    when_i_run_command(
        context,
        "ufw default deny incoming",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw default deny outgoing",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw allow from 10.0.0.0/8",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw allow from 172.16.0.0/12",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw allow from 192.168.0.0/16",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw allow out to 10.0.0.0/8",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw allow out to 172.16.0.0/12",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context,
        "ufw allow out to 192.168.0.0/16",
        "with sudo",
        machine_name=machine_name,
    )
    when_i_run_command(
        context, "ufw allow ssh", "with sudo", machine_name=machine_name
    )
    # We expect DNS to be working, but don't really want to set a server up...
    when_i_run_command(
        context, "ufw allow out 53", "with sudo", machine_name=machine_name
    )
    when_i_run_command(
        context,
        "ufw --force enable",
        "with sudo",
        machine_name=machine_name,
    )


@when(
    "I create a response overlay for `{endpoint}` with response code "
    "`{response_code}` and error message `{error_message}`"
)
def create_response_overlay(context, endpoint, response_code, error_message):
    text = f"""
{{
    "https://contracts.canonical.com{endpoint}": [
    {{
        "code": "{response_code}",
        "response": {{
            "error": "{error_message}"
        }}
    }}
    ]
}}
    """
    when_i_create_file_with_content(
        context=context,
        file_path="/tmp/response-overlay.json",
        text=text,
    )


@when("I start a `{mode}` TLS server on port `{port}`")
def start_fault_server(context, mode, port):
    """Serve `localhost` over TLS and misbehave once a request arrives.

    `mode` is "stall" (never respond) or "drop" (close without responding).
    The server certificate is trusted by the machine.
    """
    when_i_push_file(context, "fault_server.py")
    when_i_create_file_with_content(
        context,
        "/tmp/fault_server_openssl.cnf",
        text=FAULT_SERVER_OPENSSL_CONFIG,
    )
    # Several servers can run at once and share one trusted certificate
    cert_setup = (
        "[ -f /tmp/fault_server_cert.pem ] ||"
        " (openssl req -x509 -newkey rsa:2048 -nodes -days 2"
        " -config /tmp/fault_server_openssl.cnf"
        " -keyout /tmp/fault_server_key.pem"
        " -out /tmp/fault_server_cert.pem &&"
        " cp /tmp/fault_server_cert.pem"
        " /usr/local/share/ca-certificates/fault_server.crt &&"
        " update-ca-certificates)"
    )
    when_i_run_command(context, 'sh -c "{}"'.format(cert_setup), "with sudo")
    when_i_run_command(
        context,
        "systemd-run --unit fault-server-{port} python3"
        " /tmp/fault_server.py /tmp/fault_server_cert.pem"
        " /tmp/fault_server_key.pem {port} {mode}".format(
            port=port, mode=mode
        ),
        "with sudo",
    )
