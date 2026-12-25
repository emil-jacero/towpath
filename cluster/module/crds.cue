package towpath

#crds: {
	"projects.towpath.jacero.se": {
		// The two objects that a person writes, on the page or by hand. The manager does what they say, and tells in `status` what
		// became of it. The names below `status` are for reading only: nobody but the manager writes them.
		apiVersion: "apiextensions.k8s.io/v1"
		kind:       "CustomResourceDefinition"
		metadata: name: "projects.towpath.jacero.se"
		spec: {
			group: "towpath.jacero.se"
			scope: "Namespaced"
			names: {kind: "Project", plural: "projects", singular: "project"}
			versions: [{
				name:    "v1alpha1"
				served:  true
				storage: true
				subresources: status: {}
				additionalPrinterColumns: [{
					name: "Account", type: "string", jsonPath: ".spec.account"
				}, {
					name: "Ready", type: "string", jsonPath: ".status.conditions[?(@.type=='Ready')].status"
				}, {
					name: "Why", type: "string", jsonPath: ".status.conditions[?(@.type=='Ready')].message"
				}]
				schema: openAPIV3Schema: {
					type:        "object"
					description: "What a thread works on. Its repos lie side by side in the folder of each session."
					required: ["spec"]
					properties: {
						spec: {
							type: "object"
							required: ["repos"]
							properties: {
								account: {
									type:        "string"
									description: "The GitHub account whose token goes along with what a session asks there. Without it, a session reads public repos only."
									maxLength:   39
									"x-kubernetes-validations": [{
										rule:    "self.matches('^[A-Za-z0-9][A-Za-z0-9_-]*$')"
										message: "not the name of a GitHub account"
									}]
								}
								repos: {
									type:     "array"
									minItems: 1
									maxItems: 20
									"x-kubernetes-validations": [{
										rule:    "self.all(r, self.exists_one(s, (has(s.folder) ? s.folder : s.name.split('/')[1]) == (has(r.folder) ? r.folder : r.name.split('/')[1])))"
										message: "two repos would lie in the same folder. Give one of them another `folder`"
									}]
									items: {
										type: "object"
										required: ["name"]
										properties: {
											name: {
												type:        "string"
												description: "The repo on GitHub, as owner/repo."
												maxLength:   140
												"x-kubernetes-validations": [{
													rule:    "self.matches('^[A-Za-z0-9][A-Za-z0-9-]*/[.]*[A-Za-z0-9_][A-Za-z0-9._-]*$')"
													message: "write a repo of GitHub as owner/repo, without its address"
												}]
											}
											folder: {
												type:        "string"
												description: "The folder that it is cloned into. Without it, the name of the repo."
												maxLength:   100
												"x-kubernetes-validations": [{
													rule:    "self.matches('^[.]*[A-Za-z0-9_][A-Za-z0-9._-]*$')"
													message: "not the name of a folder. Letters, digits, dots, - and _ can stand in it"
												}]
											}
										}
									}
								}
							}
						}
						status: {
							type: "object"
							properties: {
								checked: {
									type:        "object"
									description: "What GitHub said of the repos, asked from a sandbox as a session would ask."
									properties: {
										version: {type: "string", description: "Of the project that was looked at."}
										at: {type: "string", format: "date-time"}
										error: {type: "string", description: "Why nothing could be found out."}
										repos: {
											type: "array"
											items: {
												type: "object"
												required: ["name"]
												properties: {
													name: type: "string"
													clone: {type: "boolean", description: "A session can clone it."}
													push: {type: "boolean", description: "A session can push to it."}
													branch: {type: "string", description: "The main branch."}
													guarded: {type: "string", enum: ["yes", "no", "unknown"], description: "Whether the main branch takes changes only by a rule."}
													setup: {type: "string", description: "The command of its towpath.toml that prepares it."}
													error: {type: "string", description: "Why a session cannot work with it."}
												}
											}
										}
									}
								}
								observedGeneration: {type: "integer", format: "int64"}
								conditions: {
									type:                     "array"
									"x-kubernetes-list-type": "map"
									"x-kubernetes-list-map-keys": ["type"]
									items: {
										type: "object"
										required: ["type", "status", "lastTransitionTime", "reason", "message"]
										properties: {
											type: type: "string"
											status: {type: "string", enum: ["True", "False", "Unknown"]}
											observedGeneration: {type: "integer", format: "int64"}
											lastTransitionTime: {type: "string", format: "date-time"}
											reason: type:  "string"
											message: type: "string"
										}
									}
								}
							}
						}
					}
				}
			}]
		}
	}
}
#crds: {
	"threads.towpath.jacero.se": {
		apiVersion: "apiextensions.k8s.io/v1"
		kind:       "CustomResourceDefinition"
		metadata: name: "threads.towpath.jacero.se"
		spec: {
			group: "towpath.jacero.se"
			scope: "Namespaced"
			names: {kind: "Thread", plural: "threads", singular: "thread"}
			versions: [{
				name:    "v1alpha1"
				served:  true
				storage: true
				subresources: status: {}
				additionalPrinterColumns: [{
					name: "Project", type: "string", jsonPath: ".spec.project"
				}, {
					name: "State", type: "string", jsonPath: ".status.state"
				}, {
					name: "Awake", type: "boolean", jsonPath: ".status.awake"
				}, {
					name: "Phase", type: "string", jsonPath: ".status.phase"
				}, {
					name: "Title", type: "string", jsonPath: ".status.title"
				}, {
					name: "Age", type: "date", jsonPath: ".metadata.creationTimestamp"
				}]
				schema: openAPIV3Schema: {
					type:        "object"
					description: "One piece of work, with one session of Claude Code in a sandbox of its own."
					required: ["spec"]
					properties: {
						spec: {
							type: "object"
							required: ["project", "idea"]
							"x-kubernetes-validations": [{
								rule: "self.project == oldSelf.project", message: "a thread stays in its project"
							}, {
								rule: "self.idea == oldSelf.idea", message: "the session has these words already. Write to it, or start another thread"
							}, {
								rule: "(has(self.model) ? self.model : '') == (has(oldSelf.model) ? oldSelf.model : '')", message: "the session runs with this model already"
							}, {
								rule: "self.closed || !oldSelf.closed", message: "a closed thread has lost its sandbox. Start another one"
							}]
							properties: {
								project: {
									type:        "string"
									description: "The name of a Project in the same namespace."
									minLength:   1
									maxLength:   63
								}
								idea: {
									type:        "string"
									description: "What shall be there at the end, in the words of the person. The session begins with them."
									maxLength:   20000
									"x-kubernetes-validations": [{
										rule:    "self.matches('[^ \\t\\r\\n]')"
										message: "write what shall be there at the end. The session begins with these words"
									}]
								}
								model: {
									type:        "string"
									description: "The model of Claude Code, such as opus. Without it, the one that Claude Code takes by itself."
									maxLength:   100
									pattern:     "^[A-Za-z0-9][A-Za-z0-9._:\\[\\]-]*$"
								}
								closed: {
									type:        "boolean"
									description: "Ends the thread. Its sandbox goes, with all in it that was not pushed."
									default:     false
								}
							}
						}
						status: {
							type: "object"
							properties: {
								state: {
									type: "string"
									enum: ["waits-for-a-place", "starting", "works", "waits-for-you", "asks-permission", "idle", "failed", "closed"]
								}
								since: {type: "string", format: "date-time"}
								awake: type: "boolean"
								phase: type: "string"
								title: {type: "string", description: "The name that the session gave its thread."}
								step: {type: "string", description: "Where it failed."}
								error: {type: "string", description: "With what words it failed."}
								notes: {type: "array", items: type: "string", description: "What went wrong at the start and did not stop it."}
								sandbox: {type: "string", description: "Its name in Substrate."}
								port: {type: "integer", description: "The port in the pod of the manager that leads to the Inbox of the session."}
								linked: type: "boolean"
								questions: {type: "integer", description: "How many conversations wait for the person."}
								talk: {type: "string", description: "The conversation of the Inbox to open."}
							}
						}
					}
				}
			}]
		}
	}
}
