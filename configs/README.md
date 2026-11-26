# configs/

## `gns3_server.ini.bak`

Structural backup of the original GNS3 server configuration
(`C:\Users\Asus\AppData\Roaming\GNS3\2.2\gns3_server.ini`) taken before Task 0.1
moved images/projects/appliances/configs to `D:\SierraNet-ISP\gns3\` and set
`auth = False`.

The `password` value has been redacted (`password = REDACTED`) so no credential
lives in git. All other lines are kept verbatim as a structural reference.

To roll back this configuration you must re-enable authentication and reset the
password: restore the file with `auth = True`, then set a new `password` by
running `gns3server --help`-documented auth setup or re-saving the GNS3 GUI
preferences, which regenerates the hash. The original hash is intentionally not
recoverable from this repository.
