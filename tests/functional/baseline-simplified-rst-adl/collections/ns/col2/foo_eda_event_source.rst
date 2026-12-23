.. Created with antsibull-docs <ANTSIBULL_DOCS_VERSION>

ns.col2.foo event source -- Receive events from foo
+++++++++++++++++++++++++++++++++++++++++++++++++++

This EDA event source plugin is part of the `ns.col2 collection <https://galaxy.ansible.com/ui/repo/published/ns/col2/>`_ (version 0.0.1).

It is not included in ``ansible-core``.
To check whether it is installed, run ``ansible-galaxy collection list``.

To install it, use: :code:`ansible\-galaxy collection install ns.col2`.

To use it in a playbook, specify: ``ns.col2.foo``.


.. contents::
   :local:
   :depth: 1


Synopsis
--------

- A dummy even source for documentation testing purposes.


Aliases: bam






Parameters
----------

.. raw:: html

  <table style="width: 100%;">
  <thead>
    <tr>
    <th><p>Parameter</p></th>
    <th><p>Comments</p></th>
  </tr>
  </thead>
  <tbody>
  <tr>
    <td valign="top">
      <div class="ansibleOptionAnchor" id="parameter-bar"></div>
      <p style="display: inline;"><strong>bar</strong></p>
      <a class="ansibleOptionLink" href="#parameter-bar" title="Permalink to this option"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">integer</span>
      </p>

    </td>
    <td valign="top">
      <p>Something optional.</p>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <div class="ansibleOptionAnchor" id="parameter-foo"></div>
      <p style="display: inline;"><strong>foo</strong></p>
      <a class="ansibleOptionLink" href="#parameter-foo" title="Permalink to this option"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">string</span>
        / <span style="color: red;">required</span>
      </p>

    </td>
    <td valign="top">
      <p>The foo.</p>
    </td>
  </tr>
  </tbody>
  </table>






Examples
--------

.. code-block:: yaml

    - ns.col2.foo:
        foo: Some foo.
        bar: 3




Returned Event Format
---------------------

.. raw:: html

  <table style="width: 100%;">
  <thead>
    <tr>
    <th colspan="3"><p>Key</p></th>
    <th><p>Description</p></th>
  </tr>
  </thead>
  <tbody>
  <tr>
    <td colspan="3" valign="top">
      <div class="ansibleOptionAnchor" id="return-foo_event"></div>
      <p style="display: inline;"><strong>foo_event</strong></p>
      <a class="ansibleOptionLink" href="#return-foo_event" title="Permalink to this return value"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">dictionary</span>
      </p>
    </td>
    <td valign="top">
      <p>A foo event.</p>
      <p style="margin-top: 8px;"><b>Returned:</b> always</p>
    </td>
  </tr>
  <tr>
    <td></td>
    <td colspan="2" valign="top">
      <div class="ansibleOptionAnchor" id="return-foo_event/event"></div>
      <p style="display: inline;"><strong>event</strong></p>
      <a class="ansibleOptionLink" href="#return-foo_event/event" title="Permalink to this return value"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">dictionary</span>
      </p>
    </td>
    <td valign="top">
      <p>The event data. The keys depend on <code class="ansible-return-value literal notranslate"><a class="reference internal" href="#return-foo_event/metadata/event_type"><span class="std std-ref"><span class="pre">foo_event.metadata.event_type</span></span></a></code>.</p>
      <p style="margin-top: 8px;"><b>Returned:</b> always</p>
      <p style="margin-top: 8px; color: blue; word-wrap: break-word; word-break: break-all;"><b style="color: black;">Sample:</b> <code>{&#34;bar&#34;: 987, &#34;foo&#34;: 123, &#34;something&#34;: &#34;else&#34;}</code></p>
    </td>
  </tr>
  <tr>
    <td></td>
    <td colspan="2" valign="top">
      <div class="ansibleOptionAnchor" id="return-foo_event/metadata"></div>
      <p style="display: inline;"><strong>metadata</strong></p>
      <a class="ansibleOptionLink" href="#return-foo_event/metadata" title="Permalink to this return value"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">dictionary</span>
      </p>
    </td>
    <td valign="top">
      <p>Event metadata. All event types have the same keys.</p>
      <p style="margin-top: 8px;"><b>Returned:</b> always</p>
    </td>
  </tr>
  <tr>
    <td></td>
    <td></td>
    <td valign="top">
      <div class="ansibleOptionAnchor" id="return-foo_event/metadata/event_type"></div>
      <p style="display: inline;"><strong>event_type</strong></p>
      <a class="ansibleOptionLink" href="#return-foo_event/metadata/event_type" title="Permalink to this return value"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">string</span>
      </p>
    </td>
    <td valign="top">
      <p>The event type.</p>
      <p style="margin-top: 8px;"><b>Returned:</b> success</p>
      <p style="margin-top: 8px;"><b>Can only return:</b></p>
      <ul>
        <li><p><code>&#34;foo&#34;</code></p></li>
        <li><p><code>&#34;bar&#34;</code></p></li>
      </ul>

      <p style="margin-top: 8px; color: blue; word-wrap: break-word; word-break: break-all;"><b style="color: black;">Sample:</b> <code>&#34;foo&#34;</code></p>
    </td>
  </tr>
  <tr>
    <td></td>
    <td></td>
    <td valign="top">
      <div class="ansibleOptionAnchor" id="return-foo_event/metadata/foo"></div>
      <p style="display: inline;"><strong>foo</strong></p>
      <a class="ansibleOptionLink" href="#return-foo_event/metadata/foo" title="Permalink to this return value"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">string</span>
      </p>
    </td>
    <td valign="top">
      <p>The magic foo.</p>
      <p style="margin-top: 8px;"><b>Returned:</b> success</p>
    </td>
  </tr>
  <tr>
    <td></td>
    <td></td>
    <td valign="top">
      <div class="ansibleOptionAnchor" id="return-foo_event/metadata/version"></div>
      <p style="display: inline;"><strong>version</strong></p>
      <a class="ansibleOptionLink" href="#return-foo_event/metadata/version" title="Permalink to this return value"></a>
      <p style="font-size: small; margin-bottom: 0;">
        <span style="color: purple;">string</span>
      </p>
    </td>
    <td valign="top">
      <p>Event format version.</p>
      <p style="margin-top: 8px;"><b>Returned:</b> success</p>
      <p style="margin-top: 8px; color: blue; word-wrap: break-word; word-break: break-all;"><b style="color: black;">Sample:</b> <code>&#34;1.0.0&#34;</code></p>
    </td>
  </tr>


  </tbody>
  </table>
