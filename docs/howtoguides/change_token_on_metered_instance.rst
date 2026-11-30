.. _change_token_on_metered_instance:

How to change your Pro token on a metered instance
**************************************************

:ref:`Public Cloud Ubuntu Pro <expl-about-pro-cpc>` instances are attached
on first boot to a token, and your cloud provider bills you for the
instance. You may want to attach a different token instead. For example, you
may have purchased a legacy add-on and need to use the token from that
subscription.

The ``ubuntu-pro-auto-attach`` package must be removed first. Otherwise, the
instance automatically re-attaches to the metered token after you detach it.
See :ref:`what-is-auto-attach` for details.

.. warning::

    Changing the token does **not** stop your cloud provider from billing
    you for the Ubuntu Pro instance. Billing is handled entirely by the cloud
    provider, and detaching or removing ``ubuntu-pro-auto-attach`` has no
    effect on it. To stop being billed, stop running the instance.

#. Remove the ``ubuntu-pro-auto-attach`` package so the instance does not
   re-attach automatically:

   .. code-block:: bash

       sudo apt remove ubuntu-pro-auto-attach

#. Detach the metered token:

   .. code-block:: bash

       sudo pro detach

#. Attach your token, which you can find in your
   `Ubuntu Pro dashboard <pro_dashboard_>`_:

   .. code-block:: bash

       sudo pro attach <token>

You can verify the result with ``pro status``.

.. LINKS

.. include:: ../links.txt
