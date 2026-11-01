$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "User") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "Machine")
$env:AWS_PROFILE = "jobmarket"
$env:AWS_DEFAULT_REGION = "us-east-1"
Set-Location infrastructure/terraform
terraform plan -out=stage3.tfplan -no-color

