NAME           = corelog
TAG            = $(shell git describe --tags --always --dirty)
TS             = $(shell git log -1 --format=%cI)
REGISTRY       = registry.example.com
IMAGE          = $(REGISTRY)/$(NAME):$(TAG)
IMAGE_LATEST   = $(REGISTRY)/$(NAME):latest
PORTS          = -p 5053:53/udp -p 5053:53/tcp -p 9153:9153/tcp
ALPINE_VERSION = latest

# Insert your own overrides in make.defs
-include make.defs

all: build

version:
	@echo $(TAG)

build:
	docker buildx build -t $(IMAGE) -f ./Dockerfile . \
	  --build-arg alpine_version=$(ALPINE_VERSION) --build-arg corelog_version=$(TAG) --build-arg timestamp=$(TS) \
	  --build-arg http_proxy=$$http_proxy --build-arg https_proxy=$$https_proxy --build-arg no_proxy=$$no_proxy

push: build
	docker push $(IMAGE)
	docker tag $(IMAGE) $(IMAGE_LATEST)
	docker push $(IMAGE_LATEST)

run: build
	docker run --rm -ti --name $(NAME) -h $(NAME) \
	$(PORTS) \
	$(IMAGE)

clean:
	docker rmi $(IMAGE) -f
	docker image prune -f
	docker container prune -f
	docker volume prune -f
	docker network prune -f
	docker system prune -f
	docker buildx prune -a -f

.PHONY: build push run clean
