(function () {
  document.documentElement.classList.add("js");

  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var addMarketplace = document.getElementById("add-marketplace");
  var installDialog = document.getElementById("install");
  var installClose = document.getElementById("install-close");
  var installStatus = document.getElementById("install-status");
  var installClosing = false;

  function requestInstallClose() {
    if (!installDialog || !installDialog.open || installClosing) {
      return;
    }
    installClosing = true;
    installDialog.classList.add("closing");
    var delay = reduced ? 0 : 180;
    window.setTimeout(function () {
      installDialog.close();
      installDialog.classList.remove("closing");
      installClosing = false;
    }, delay);
  }

  function openInstall() {
    if (!addMarketplace || !installDialog) {
      return;
    }
    installStatus.textContent = "";
    installDialog.querySelectorAll(".install-method").forEach(function (method) {
      method.open = false;
    });
    installDialog.showModal();
    installClose.focus();
  }

  function copyInstallText(button, status) {
    var code = document.getElementById(button.getAttribute("data-copy"));
    function showCopyFallback() {
      status.textContent = "Select the text and copy it manually.";
    }
    if (!navigator.clipboard || !navigator.clipboard.writeText) {
      showCopyFallback();
      return;
    }
    navigator.clipboard.writeText(code.textContent).then(function () {
      status.textContent = "Copied to clipboard.";
    }, showCopyFallback);
  }

  function bindProviderOptions(container, radioName, status) {
    var providerChoices = container.querySelectorAll('input[name="' + radioName + '"]');
    providerChoices.forEach(function (choice) {
      choice.addEventListener("change", function () {
        providerChoices.forEach(function (provider) {
          var methods = document.getElementById(provider.getAttribute("aria-controls"));
          methods.hidden = !provider.checked;
        });
        status.textContent = "";
      });
    });
    container.querySelectorAll("[data-copy]").forEach(function (button) {
      button.addEventListener("click", function () {
        copyInstallText(button, status);
      });
    });
    container.querySelectorAll(".install-method").forEach(function (method) {
      method.addEventListener("toggle", function () {
        if (method.open) {
          status.textContent = "";
        }
      });
    });
  }

  if (addMarketplace && installDialog) {
    addMarketplace.addEventListener("click", openInstall);
    bindProviderOptions(installDialog, "install-provider", installStatus);
    if (installClose) {
      installClose.addEventListener("click", requestInstallClose);
    }
    installDialog.addEventListener("click", function (event) {
      if (event.target === installDialog) {
        requestInstallClose();
      }
    });
    installDialog.addEventListener("cancel", function (event) {
      event.preventDefault();
      requestInstallClose();
    });
    installDialog.addEventListener("close", function () {
      addMarketplace.focus();
    });
  }

  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var details = Array.prototype.slice.call(document.querySelectorAll(".detail"));
  var form = document.getElementById("find-form");
  var input = document.getElementById("find-input");
  var useRadios = Array.prototype.slice.call(
    document.querySelectorAll('#find-form input[name="use"]')
  );
  var kindRadios = Array.prototype.slice.call(
    document.querySelectorAll('#panel input[name="kind"]')
  );
  var emptyState = document.getElementById("empty-state");
  var emptyMessage = document.getElementById("empty-message");
  var clearButton = document.getElementById("clear-search");
  var dialog = document.getElementById("panel");
  var panelTitle = document.getElementById("panel-title");
  var panelLogo = document.getElementById("panel-logo");
  var panelMeta = document.getElementById("panel-meta");
  var panelDesc = document.getElementById("panel-desc");
  var panelKinds = document.getElementById("panel-kinds");
  var panelBody = document.getElementById("panel-body");
  var panelSource = document.getElementById("panel-source");
  var panelInstall = document.getElementById("panel-install");
  var pluginInstall = document.getElementById("plugin-install");
  var pluginInstallTitle = document.getElementById("plugin-install-title");
  var pluginInstallClose = document.getElementById("plugin-install-close");
  var pluginInstallStatus = document.getElementById("plugin-install-status");
  var pluginInstallBody = document.getElementById("plugin-install-body");
  var skillInstall = document.getElementById("skill-install");
  var closeButton = document.getElementById("panel-close");
  if (!cards.length || !details.length || !dialog) {
    return;
  }

  var lastCard = null;
  var closing = false;

  var openSkillInstall = skillInstall ? bindSkillInstaller() : null;

  function bindSkillInstaller() {
    var skillTitle = document.getElementById("skill-install-title");
    var skillClose = document.getElementById("skill-install-close");
    var skillStatus = document.getElementById("skill-install-status");
    var skillCommand = document.getElementById("install-skill-command");
    var skillPrompt = document.getElementById("install-skill-prompt");
    var skillUnavailable = document.getElementById("skill-install-unavailable");
    var skillProviders = Array.prototype.slice.call(
      skillInstall.querySelectorAll('input[name="skill-install-provider"]')
    );
    var skillOpenCode = skillProviders.find(function (provider) {
      return provider.value === "opencode";
    });
    var commandTemplate = skillCommand.textContent;
    var promptTemplate = skillPrompt.textContent;
    var skillTrigger;

    skillProviders.forEach(function (provider) {
      provider.addEventListener("change", fillSkillInstructions);
    });
    skillInstall.querySelectorAll("[data-copy]").forEach(function (button) {
      button.addEventListener("click", function () {
        copyInstallText(button, skillStatus);
      });
    });
    skillClose.addEventListener("click", function () {
      skillInstall.close();
    });
    skillInstall.addEventListener("click", function (event) {
      if (event.target === skillInstall) {
        skillInstall.close();
      }
    });

    function fillSkillInstructions() {
      var provider = skillProviders.find(function (choice) {
        return choice.checked;
      });
      skillCommand.textContent = commandTemplate
        .replace("{target}", provider.value)
        .replace("{argument}", function () {
          return skillTrigger.getAttribute("data-skill-argument");
        });
      skillPrompt.textContent = promptTemplate
        .replace("{agent}", provider.getAttribute("data-agent"))
        .replace("{target}", provider.value)
        .replace("{skill}", function () {
          return skillTrigger.getAttribute("data-install-skill");
        });
      skillStatus.textContent = "";
    }

    return function (button) {
      skillTrigger = button;
      skillTitle.textContent = "Install " + button.getAttribute("data-install-skill");
      skillOpenCode.disabled = button.getAttribute("data-opencode-unavailable") === "true";
      skillUnavailable.hidden = !skillOpenCode.disabled;
      if (skillOpenCode.disabled && skillOpenCode.checked) {
        skillOpenCode.checked = false;
        skillProviders[0].checked = true;
      }
      skillInstall.querySelectorAll(".install-method").forEach(function (method) {
        method.open = false;
      });
      fillSkillInstructions();
      button.focus();
      skillInstall.showModal();
      skillClose.focus();
    };
  }

  function checkedValue(radios, fallback) {
    var checked = radios.filter(function (radio) {
      return radio.checked;
    })[0];
    return checked ? checked.value : fallback;
  }

  function optionLabel(radio) {
    return radio.closest("label");
  }

  function optionText(radio) {
    var text = optionLabel(radio).querySelector(".seg-text");
    return text ? text.textContent : radio.value;
  }

  function setOptionCount(radio, count) {
    var slot = optionLabel(radio).querySelector(".seg-count");
    if (slot) {
      slot.textContent = String(count);
    }
  }

  function detailFor(card) {
    var slug = card.getAttribute("data-plugin");
    return details.filter(function (section) {
      return section.id === slug;
    })[0];
  }

  function countSupplyMatches(detail, query) {
    if (!detail) {
      return 0;
    }
    var count = 0;
    Array.prototype.slice
      .call(detail.querySelectorAll(".supply"))
      .forEach(function (row) {
        var name = row.querySelector(".supply-name").textContent;
        var description = row.querySelector(".supply-desc").textContent;
        if ((name + " " + description).toLowerCase().indexOf(query) !== -1) {
          count += 1;
        }
      });
    return count;
  }

  function fillUseCounts() {
    useRadios.forEach(function (radio) {
      var count = cards.filter(function (card) {
        return radio.value === "all" || card.getAttribute("data-shelf") === radio.value;
      }).length;
      setOptionCount(radio, count);
    });
  }

  function emptyText(query, use, useLabel) {
    if (query && use !== "all") {
      return 'No plugin matches "' + query + '" in ' + useLabel + ".";
    }
    if (query) {
      return 'No plugin matches "' + query + '".';
    }
    return "No plugins in " + useLabel + ".";
  }

  function applyFilter() {
    var query = input.value.trim().toLowerCase();
    var checked = useRadios.filter(function (radio) {
      return radio.checked;
    })[0];
    var use = checked ? checked.value : "all";
    var visible = 0;
    cards.forEach(function (card) {
      var detail = detailFor(card);
      var nameMatch = !query || card.textContent.toLowerCase().indexOf(query) !== -1;
      var supplyCount = query ? countSupplyMatches(detail, query) : 0;
      var shelfOk = use === "all" || card.getAttribute("data-shelf") === use;
      var show = shelfOk && (nameMatch || supplyCount > 0);
      card.closest("li").hidden = !show;
      var note = card.querySelector(".card-match");
      if (note) {
        if (show && supplyCount > 0 && !nameMatch) {
          note.hidden = false;
          note.textContent =
            supplyCount + (supplyCount === 1 ? " match" : " matches");
        } else {
          note.hidden = true;
          note.textContent = "";
        }
      }
      if (show) {
        visible += 1;
      }
    });
    if (visible === 0) {
      emptyMessage.textContent = emptyText(
        input.value.trim(),
        use,
        checked ? optionText(checked) : use
      );
      emptyState.hidden = false;
    } else {
      emptyState.hidden = true;
    }
  }

  function applyKind() {
    var kind = checkedValue(kindRadios, "all");
    Array.prototype.forEach.call(
      panelBody.querySelectorAll(".kind-group"),
      function (group) {
        group.hidden = kind !== "all" && group.getAttribute("data-kind") !== kind;
      }
    );
  }

  function fillKindTabs() {
    var groups = Array.prototype.slice.call(
      panelBody.querySelectorAll(".kind-group")
    );
    var total = 0;
    var kinds = 0;
    kindRadios.forEach(function (radio) {
      if (radio.value === "all") {
        return;
      }
      var count = 0;
      groups.forEach(function (group) {
        if (group.getAttribute("data-kind") === radio.value) {
          count += group.querySelectorAll(".supply").length;
        }
      });
      setOptionCount(radio, count);
      optionLabel(radio).hidden = count === 0;
      total += count;
      if (count > 0) {
        kinds += 1;
      }
    });
    kindRadios.forEach(function (radio) {
      if (radio.value === "all") {
        setOptionCount(radio, total);
      }
    });
    panelKinds.hidden = kinds <= 1;
  }

  if (form) {
    input.addEventListener("input", applyFilter);
    useRadios.forEach(function (radio) {
      radio.addEventListener("change", applyFilter);
    });
    form.addEventListener("submit", function (event) {
      event.preventDefault();
    });
  }
  kindRadios.forEach(function (radio) {
    radio.addEventListener("change", applyKind);
  });
  clearButton.addEventListener("click", function () {
    input.value = "";
    useRadios.forEach(function (radio) {
      radio.checked = radio.value === "all";
    });
    applyFilter();
    input.focus();
  });

  function setHash(slug) {
    var base = location.pathname + location.search;
    var next = slug ? base + "#" + slug : base;
    if (location.pathname + location.search + location.hash !== next) {
      history.pushState(null, "", next);
    }
  }

  function fillPanel(detail, card) {
    if (skillInstall && skillInstall.open) {
      skillInstall.close();
    }
    var heading = detail.querySelector("h2");
    var desc = detail.querySelector(".detail-desc");
    var meta = detail.querySelector(".detail-meta");
    var source = detail.querySelector(".source a");
    var logo = card
      ? card.querySelector(".logo")
      : detail.querySelector(".logo");
    panelTitle.textContent = heading ? heading.textContent : "";
    panelDesc.textContent = desc ? desc.textContent : "";
    panelMeta.textContent = "";
    if (meta) {
      Array.prototype.forEach.call(meta.children, function (child) {
        panelMeta.appendChild(child.cloneNode(true));
      });
    }
    if (panelLogo) {
      panelLogo.textContent = "";
      if (logo) {
        Array.prototype.forEach.call(logo.children, function (child) {
          panelLogo.appendChild(child.cloneNode(true));
        });
      }
    }
    panelBody.textContent = "";
    var requires = detail.querySelector(".setup-requires");
    if (requires) {
      panelBody.appendChild(requires.cloneNode(true));
    }
    if (pluginInstall.open) {
      pluginInstall.close();
    }
    var options = detail.querySelector(".plugin-install-options");
    var methods = detail.querySelector(".setup-methods");
    panelInstall.hidden = !options && !methods;
    pluginInstallTitle.textContent = "Install " + panelTitle.textContent;
    pluginInstallBody.textContent = "";
    if (options) {
      pluginInstallBody.appendChild(options.content.cloneNode(true));
      bindProviderOptions(pluginInstallBody, "plugin-install-provider", pluginInstallStatus);
    } else if (methods) {
      pluginInstallBody.appendChild(methods.cloneNode(true));
    }
    Array.prototype.forEach.call(
      detail.querySelectorAll(".kind-group"),
      function (group) {
        panelBody.appendChild(group.cloneNode(true));
      }
    );
    if (skillInstall) {
      panelBody.querySelectorAll("[data-install-skill]").forEach(function (button) {
        button.addEventListener("click", function () {
          openSkillInstall(button);
        });
      });
    }
    if (source) {
      panelSource.setAttribute("href", source.getAttribute("href"));
    }
  }

  function openPanel(slug, card, pushHash) {
    var detail = details.filter(function (section) {
      return section.id === slug;
    })[0];
    if (!detail) {
      return;
    }
    lastCard = card || lastCard;
    fillPanel(detail, card);
    kindRadios.forEach(function (radio) {
      radio.checked = radio.value === "all";
    });
    fillKindTabs();
    applyKind();
    panelBody.scrollTop = 0;
    if (pushHash !== false) {
      setHash(slug);
    }
    if (!dialog.open) {
      dialog.showModal();
    }
    closeButton.focus();
  }

  function requestClose() {
    if (!dialog.open || closing) {
      return;
    }
    closing = true;
    if (skillInstall && skillInstall.open) {
      skillInstall.close();
    }
    if (pluginInstall.open) {
      pluginInstall.close();
    }
    dialog.classList.add("closing");
    var delay = reduced ? 0 : 180;
    window.setTimeout(function () {
      dialog.close();
      dialog.classList.remove("closing");
      closing = false;
    }, delay);
  }

  panelInstall.addEventListener("click", function () {
    pluginInstallStatus.textContent = "";
    pluginInstallBody.querySelectorAll(".install-method").forEach(function (method) {
      method.open = false;
    });
    panelInstall.focus();
    pluginInstall.showModal();
    pluginInstallBody.scrollTop = 0;
    pluginInstallClose.focus();
  });
  pluginInstallClose.addEventListener("click", function () {
    pluginInstall.close();
  });
  pluginInstall.addEventListener("click", function (event) {
    if (event.target === pluginInstall) {
      pluginInstall.close();
    }
  });

  closeButton.addEventListener("click", requestClose);
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) {
      requestClose();
    }
  });
  dialog.addEventListener("cancel", function (event) {
    event.preventDefault();
    requestClose();
  });
  dialog.addEventListener("close", function () {
    setHash(null);
    if (lastCard) {
      lastCard.focus();
    }
  });

  cards.forEach(function (card) {
    card.addEventListener("click", function (event) {
      event.preventDefault();
      openPanel(card.getAttribute("data-plugin"), card);
    });
  });

  function syncFromHash() {
    var slug = decodeURIComponent(location.hash.slice(1));
    var known = details.some(function (section) {
      return section.id === slug;
    });
    if (known) {
      openPanel(slug, null, false);
    } else if (dialog.open) {
      requestClose();
    }
  }

  window.addEventListener("hashchange", syncFromHash);
  fillUseCounts();
  if (location.hash) {
    syncFromHash();
  }
  applyFilter();
})();
