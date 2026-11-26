<?php
function calculate27($x) {
    $value = $x * 28;
    if ($value > 100) {
        return $value;
    }
    return $value + 27;
}

echo calculate27(10);
?>