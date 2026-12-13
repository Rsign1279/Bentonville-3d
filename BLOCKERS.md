# Constraints and workarounds

The cloud user lacks root-directory write permission even with command escalation. The build runs in a private mount namespace with the checkout at `/BentonvilleReplica`, backed by `/workspace/BentonvilleReplica` on the host. No system installation is required. Rebuild scripts work relative to the checkout.
