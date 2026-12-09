Feature: Client behaviour for CVE vulnerabilities API

  @uses.config.contract_token
  Scenario Outline: CVE vulnerabilities on an Ubuntu machine
    Given a `<release>` `<machine_type>` machine with ubuntu-advantage-tools installed
    When I attach `contract_token` with sudo
    # Check we can download and parse the JSON data
    And I run `pro api u.pro.security.cves.v1` as non-root
    And I push static file `security_issues_bionic.json.xz` to machine
    And I create the file `/tmp/response-overlay.json` with the following:
      """
      {
        "https://security-metadata.canonical.com/oval/com.ubuntu.bionic.pkg.json.xz": [
          {
            "code": 200,
            "response": {
              "file_path": "/tmp/security_issues_bionic.json.xz"
            }
          }]
      }
      """
    And I append the following on uaclient config:
      """
      features:
        serviceclient_url_responses: "/tmp/response-overlay.json"
      """
    And I run `pro api u.pro.security.cves.v1` as non-root
    Then API data field output matches regexp:
      """
      {
        "attributes": {
          "cves": {
            "CVE-2012-6655": {
              "cvss_score": 3.3,
              "cvss_severity": "low",
              "description": "An issue exists AccountService 0.6.37 in the\nuser_change_password_authorized_cb() function in user.c which could let a\nlocal users obtain encrypted passwords.",
              "notes": [],
              "priority": "low",
              "published_at": ".*"
            },
            "CVE-2023-3297": {
              "cvss_score": 8.1,
              "cvss_severity": "high",
              "description": "In Ubuntu's accountsservice an unprivileged local attacker can trigger a\nuse-after-free vulnerability in accountsservice by sending a D-Bus message\nto the accounts-daemon process.",
              "notes": [
                "mdeslaur> This is GHSL-2023-139\nIssue is in the Ubuntu-specific 0010-set-language.patch patch.",
                "eslerm> CWE-416"
              ],
              "priority": "medium",
              "published_at": ".*"
            },
            "CVE-2026-41991": {
              "cvss_score": 4.7,
              "cvss_severity": "medium",
              "description": "GNU gzip contains a vulnerability in the gzexe utility related to insecure\ntemporary file handling. When the mktemp utility is not available, gzexe\nfalls back to a predictable temporary file path based on the process ID,\nwhich allows a local attacker to overwrite an arbitrary file.",
              "notes": [],
              "priority": "medium",
              "published_at": ".*"
            }
          },
          "packages": {
            "accountsservice": {
              "current_version": "0.6.45-1ubuntu1.3",
              "cves": [
                {
                  "fix_origin": null,
                  "fix_status": "vulnerable",
                  "fix_version": null,
                  "name": "CVE-2012-6655"
                },
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "0.6.45-1ubuntu1.3\+esm1",
                  "name": "CVE-2023-3297"
                }
              ]
            },
            "gzip": {
              "current_version": "1.6-5ubuntu1.2",
              "cves": [
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "1.6-5ubuntu1.2\+esm1",
                  "name": "CVE-2026-41991"
                }
              ]
            },
            "libaccountsservice0": {
              "current_version": "0.6.45-1ubuntu1.3",
              "cves": [
                {
                  "fix_origin": null,
                  "fix_status": "vulnerable",
                  "fix_version": null,
                  "name": "CVE-2012-6655"
                },
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "0.6.45-1ubuntu1.3\+esm1",
                  "name": "CVE-2023-3297"
                }
              ]
            }
          }
        },
        "meta": {
          "environment_vars": []
        },
        "type": "CVEs"
      }
      """
    When I run `pro api u.pro.security.cves.v1 --data '{"unfixable": true}'` as non-root
    Then API data field output matches regexp:
      """
      {
        "attributes": {
          "cves": {
            "CVE-2012-6655": {
              "cvss_score": 3.3,
              "cvss_severity": "low",
              "description": "An issue exists AccountService 0.6.37 in the\nuser_change_password_authorized_cb() function in user.c which could let a\nlocal users obtain encrypted passwords.",
              "notes": [],
              "priority": "low",
              "published_at": ".*"
            }
          },
          "packages": {
            "accountsservice": {
              "current_version": "0.6.45-1ubuntu1.3",
              "cves": [
                {
                  "fix_origin": null,
                  "fix_status": "vulnerable",
                  "fix_version": null,
                  "name": "CVE-2012-6655"
                }
              ]
            },
            "libaccountsservice0": {
              "current_version": "0.6.45-1ubuntu1.3",
              "cves": [
                {
                  "fix_origin": null,
                  "fix_status": "vulnerable",
                  "fix_version": null,
                  "name": "CVE-2012-6655"
                }
              ]
            }
          }
        },
        "meta": {
          "environment_vars": []
        },
        "type": "CVEs"
      }
      """
    When I run `pro api u.pro.security.cves.v1 --data '{"fixable": true}'` as non-root
    Then API data field output matches regexp:
      """
      {
        "attributes": {
          "cves": {
            "CVE-2023-3297": {
              "cvss_score": 8.1,
              "cvss_severity": "high",
              "description": "In Ubuntu's accountsservice an unprivileged local attacker can trigger a\nuse-after-free vulnerability in accountsservice by sending a D-Bus message\nto the accounts-daemon process.",
              "notes": [
                "mdeslaur> This is GHSL-2023-139\nIssue is in the Ubuntu-specific 0010-set-language.patch patch.",
                "eslerm> CWE-416"
              ],
              "priority": "medium",
              "published_at": ".*"
            },
            "CVE-2026-41991": {
              "cvss_score": 4.7,
              "cvss_severity": "medium",
              "description": "GNU gzip contains a vulnerability in the gzexe utility related to insecure\ntemporary file handling. When the mktemp utility is not available, gzexe\nfalls back to a predictable temporary file path based on the process ID,\nwhich allows a local attacker to overwrite an arbitrary file.",
              "notes": [],
              "priority": "medium",
              "published_at": ".*"
            }
          },
          "packages": {
            "accountsservice": {
              "current_version": "0.6.45-1ubuntu1.3",
              "cves": [
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "0.6.45-1ubuntu1.3\+esm1",
                  "name": "CVE-2023-3297"
                }
              ]
            },
            "gzip": {
              "current_version": "1.6-5ubuntu1.2",
              "cves": [
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "1.6-5ubuntu1.2\+esm1",
                  "name": "CVE-2026-41991"
                }
              ]
            },
            "libaccountsservice0": {
              "current_version": "0.6.45-1ubuntu1.3",
              "cves": [
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "0.6.45-1ubuntu1.3\+esm1",
                  "name": "CVE-2023-3297"
                }
              ]
            }
          }
        },
        "meta": {
          "environment_vars": []
        },
        "type": "CVEs"
      }
      """
    When I apt install `accountsservice`
    And I run `pro api u.pro.security.cves.v1` as non-root
    Then API data field output matches regexp:
      """
      {
        "attributes": {
          "cves": {
            "CVE-2012-6655": {
              "cvss_score": 3.3,
              "cvss_severity": "low",
              "description": "An issue exists AccountService 0.6.37 in the\nuser_change_password_authorized_cb() function in user.c which could let a\nlocal users obtain encrypted passwords.",
              "notes": [],
              "priority": "low",
              "published_at": ".*"
            },
            "CVE-2026-41991": {
              "cvss_score": 4.7,
              "cvss_severity": "medium",
              "description": "GNU gzip contains a vulnerability in the gzexe utility related to insecure\ntemporary file handling. When the mktemp utility is not available, gzexe\nfalls back to a predictable temporary file path based on the process ID,\nwhich allows a local attacker to overwrite an arbitrary file.",
              "notes": [],
              "priority": "medium",
              "published_at": ".*"
            }
          },
          "packages": {
            "accountsservice": {
              "current_version": "0.6.45-1ubuntu1.3\+esm\d+",
              "cves": [
                {
                  "fix_origin": null,
                  "fix_status": "vulnerable",
                  "fix_version": null,
                  "name": "CVE-2012-6655"
                }
              ]
            },
            "gzip": {
              "current_version": "1.6-5ubuntu1.2",
              "cves": [
                {
                  "fix_origin": "esm-infra",
                  "fix_status": "fixed",
                  "fix_version": "1.6-5ubuntu1.2\+esm1",
                  "name": "CVE-2026-41991"
                }
              ]
            },
            "libaccountsservice0": {
              "current_version": "0.6.45-1ubuntu1.3\+esm\d+",
              "cves": [
                {
                  "fix_origin": null,
                  "fix_status": "vulnerable",
                  "fix_version": null,
                  "name": "CVE-2012-6655"
                }
              ]
            }
          }
        },
        "meta": {
          "environment_vars": []
        },
        "type": "CVEs"
      }
      """

    Examples: ubuntu release
      | release | machine_type  |
      | bionic  | lxd-container |
