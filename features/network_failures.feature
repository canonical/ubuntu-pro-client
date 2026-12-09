@uses.config.contract_token
Feature: Ensure network errors are handled gracefully across various services

  Scenario Outline: Various HTTP errors are handled gracefully on attaching contract token
    # This test simulates various HTTP errors by mocking the response from the serviceclient
    # when trying to attach contract token
    Given a `<release>` `<machine_type>` machine with ubuntu-advantage-tools installed
    # 400 Bad Request
    When I create a response overlay for `/v1/context/machines/token` with response code `400` and error message `Bad Request`
    And I append the following on uaclient config:
      """
      features:
        serviceclient_url_responses: "/tmp/response-overlay.json"
      """
    When I attempt to attach `contract_token` with sudo
    Then stderr contains substring:
      """
      Error connecting to /v1/context/machines/token: 400 {"error": "Bad Request"}
      """
    Then the machine is unattached
    # 404 Not Found
    When I create a response overlay for `/v1/context/machines/token` with response code `404` and error message `Not Found`
    And I append the following on uaclient config:
      """
      features:
        serviceclient_url_responses: "/tmp/response-overlay.json"
      """
    When I attempt to attach `contract_token` with sudo
    Then stderr contains substring:
      """
      Error connecting to /v1/context/machines/token: 404 {"error": "Not Found"}
      """
    Then the machine is unattached
    # 503 Bad Gateway
    When I create a response overlay for `/v1/context/machines/token` with response code `503` and error message `Bad Gateway`
    And I append the following on uaclient config:
      """
      features:
        serviceclient_url_responses: "/tmp/response-overlay.json"
      """
    When I attempt to attach `contract_token` with sudo
    Then stderr contains substring:
      """
      Error connecting to /v1/context/machines/token: 503 {"error": "Bad Gateway"}
      """
    Then the machine is unattached

    Examples: ubuntu release
      | release  | machine_type  |
      | xenial   | lxd-container |
      | resolute | lxd-container |

  Scenario Outline: Network errors for attaching contract token are handled gracefully
    # This test simulates network failure by disabling internet connection
    # and then trying to attach contract token
    Given a `<release>` `<machine_type>` machine with ubuntu-advantage-tools installed
    When I disable any internet connection on the machine
    And I attempt to attach `contract_token` with sudo
    Then stderr contains substring:
      """
      Failed to attach machine. See https://ubuntu.com/pro/dashboard
      """
    Then the machine is unattached

    Examples: ubuntu release
      | release  | machine_type  |
      | xenial   | lxd-container |
      | resolute | lxd-container |

  Scenario Outline: Network errors for enabling Realtime kernel and Livepatch are handled gracefully
    # This test simulates network failure by disabling internet connection
    # and then trying to enable realtime-kernel or livepatch
    Given a `<release>` `<machine_type>` machine with ubuntu-advantage-tools installed
    When I attach `contract_token` with sudo and options `--no-auto-enable`
    Then the machine is attached
    Then I verify that `<service>` is disabled
    When I disable any internet connection on the machine
    And I verify that running `pro enable <service> --assume-yes` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://contracts.canonical.com/v1/contracts/
      """
    Then I verify that `<service>` is disabled

    # Realtime kernel is not supported on LXD containers so we must use a VM
    # Beginning in Resolute, realtime-kernel is in the archives and is no
    # longer managed by Pro.
    Examples: ubuntu release
      | release  | machine_type  | service         |
      | xenial   | lxd-vm        | realtime-kernel |
      | noble    | lxd-vm        | realtime-kernel |
      | xenial   | lxd-container | livepatch       |
      | resolute | lxd-container | livepatch       |

  Scenario Outline: Backends that stall or drop the connection after connecting are handled gracefully
    # The servers complete the TLS handshake and then never respond (stall)
    # or close the connection without responding (drop). These failures
    # surface from the HTTP client after the connection is established.
    Given a `<release>` `<machine_type>` machine with ubuntu-advantage-tools installed
    When I start a `stall` TLS server on port `8443`
    And I start a `drop` TLS server on port `8444`
    # Contract server, unattached
    And I change config key `contract_url` to use value `https://localhost:8443`
    And I verify that running `pro status` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://localhost:8443/
      """
    And the machine is unattached
    When I change config key `contract_url` to use value `https://localhost:8444`
    And I verify that running `pro status` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://localhost:8444/
      """
    # Security API
    When I change config key `security_url` to use value `https://localhost:8443`
    And I verify that running `pro fix USN-1234-1` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://localhost:8443/
      """
    When I change config key `security_url` to use value `https://localhost:8444`
    And I verify that running `pro fix USN-1234-1` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://localhost:8444/
      """
    # Contract server, attached
    When I change config key `contract_url` to use value `https://contracts.canonical.com`
    And I attach `contract_token` with sudo and options `--no-auto-enable`
    Then the machine is attached
    When I change config key `contract_url` to use value `https://localhost:8443`
    And I verify that running `pro enable livepatch --assume-yes` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://localhost:8443/
      """
    When I change config key `contract_url` to use value `https://localhost:8444`
    And I verify that running `pro enable livepatch --assume-yes` `with sudo` exits `1`
    Then stderr contains substring:
      """
      Failed to connect to https://localhost:8444/
      """
    # None of the failures above may have been logged as a crash
    When I run `cat /var/log/ubuntu-advantage.log` with sudo
    Then stdout does not contain substring:
      """
      Unhandled exception, please file a bug
      """

    Examples: ubuntu release
      | release  | machine_type  |
      | xenial   | lxd-container |
      | resolute | lxd-container |
