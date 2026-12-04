# Add capability `perfmon` to `ps` on Noble and later

## Scope

[LP #2148706](https://bugs.launchpad.net/ubuntu/+source/ubuntu-advantage-tools/+bug/2148706)
reports a boot-time denial on Ubuntu 24.04 (Noble), with
`apparmor` version `4.0.1really4.0.1-0ubuntu0.24.04.6` and
`ubuntu-pro-client` version `37.1ubuntu0~24.04`:

```text
apparmor="DENIED" operation="capable" class="cap" profile="ubuntu_pro_esm_cache//ps" comm="ps" capability=38 capname="perfmon"
```

CPC also sees the same denial on Ubuntu 26.04 (Resolute).

The fix grants `perfmon` only in the `ps` child profile on Noble and later
releases, matching the `cloud_id` precedent. Xenial, Bionic, Focal and Jammy,
and all other child profiles, are unchanged. As with the `cloud_id` and
`detect_virt` precedents, the fix is verified by CPC on affected images rather
than by unit tests.

## Reproduction

1. Find the latest Ubuntu Pro server AMI (replace `noble-24.04` with `resolute-26.04` for Resolute):
   ```sh
   aws ec2 describe-images --owners 099720109477 \
     --filters 'Name=name,Values=ubuntu-pro-server/images/*ubuntu-noble-24.04-amd64-pro-server-*' \
     --query 'sort_by(Images,&CreationDate)[-1].[ImageId,Name]' --output text
   ```
2. Create a key pair and a security group that allows SSH from your IP:
   ```sh
   aws ec2 create-key-pair --key-name pro-sru --query KeyMaterial --output text > pro-sru.pem
   chmod 600 pro-sru.pem
   SG=$(aws ec2 create-security-group --group-name pro-sru-tmp \
     --description "temp ssh for pro sru test" --query GroupId --output text)
   aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 22 \
     --cidr $(curl -s https://checkip.amazonaws.com)/32
   ```
3. Launch an instance from the AMI and SSH in:
   ```sh
   aws ec2 run-instances --image-id <ami> --instance-type t3.small \
     --key-name pro-sru --security-group-ids $SG
   ssh -i pro-sru.pem ubuntu@<ip>
   ```
4. Check the boot journal for the denial:
   ```sh
   sudo journalctl -b --no-pager | grep 'apparmor="DENIED"' | grep 'ubuntu_pro_esm_cache//ps'
   ```
   Without the fix, a `capname="perfmon"` denial is shown.

## Verification

1. Install a build containing this fix on the instance:
   ```sh
   sudo apt install ./ubuntu-pro-client_*.deb ./ubuntu-advantage-tools_*.deb
   ```
2. Re-run first boot:
   ```sh
   sudo pro detach --assume-yes && sudo cloud-init clean --logs --reboot
   ```
3. After the reboot, re-run the `journalctl` check from step 4 above. No `ps` denials should be shown.
   ```sh
   sudo journalctl -b --no-pager | grep 'apparmor="DENIED"' | grep 'ubuntu_pro_esm_cache//ps'
   ```
