<?php
function calculate17($x) {
    $value = $x * 18;
    if ($value > 100) {
        return $value;
    }
    return $value + 17;
}

echo calculate17(10);
?>